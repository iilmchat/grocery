"""Дозагрузка деталей Dixy через fetch() внутри очищенной страницы.

Зачем: полноценный page.goto по каждой карточке рендерит тяжёлую страницу и
идёт ~20-25 с на товар. Тот же HTML, полученный через same-origin fetch() из
уже прошедшей челлендж Qrator вкладки, приходит за 0.5-1.1 с, без рендера.

Скрипт:
- берёт cookies/clearance от одного прогрева https://dixy.ru/;
- качает HTML товаров через fetch(credentials: include);
- парсит JSON-LD Product, data-id, data-xml, магазины, крошки;
- пишет чекпоинты атомарно, не помечает битые строки как done;
- при 403/капче сохраняется и выходит;
- при смерти браузера поднимает новую сессию и продолжает с резюма.

Запуск:
    python dixy_details_fetch.py --limit 5 --dry-run
    python dixy_details_fetch.py --tabs 2
"""
import argparse
import asyncio
import json
import random
import sys
import time
from datetime import datetime, timezone

from camoufox.async_api import AsyncCamoufox

from dixy_details_http import (
    DONE_FILE,
    DETAILS,
    SOURCE,
    atomic_dump,
    build_tasks,
    load_json,
    merge_source_from_details,
    norm_id,
    parse_page,
    url_code,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOME = "https://dixy.ru/"
FAILED_FILE = "dixy_details_fetch_failed.json"
CHECKPOINT_EVERY = 50
ERR_STREAK_STOP = 12
MAX_SESSIONS = 6
FETCH_TIMEOUT = 30
PAUSE_MIN, PAUSE_MAX = 0.15, 0.45

BLOCK_MARKERS = (
    "похоже, вы робот",
    "подтвердите, что вы не робот",
    "smartcaptcha",
    "я не робот",
)

FETCH_JS = """async (u) => {
    const r = await fetch(u, {credentials: 'include',
        headers: {'Accept': 'text/html,application/xhtml+xml'}});
    const text = await r.text();
    return {status: r.status, len: text.length, text: text};
}"""


class BlockedError(RuntimeError):
    pass


class BrowserDied(RuntimeError):
    pass


def save_state(details, done, failed):
    atomic_dump(list(details.values()), DETAILS, indent=2)
    atomic_dump(sorted(done), DONE_FILE, indent=None)
    if failed:
        atomic_dump(failed, FAILED_FILE, indent=2)


def looks_blocked(status, text):
    if status in (403, 429):
        return True
    low = text[:200000].lower()
    return any(m in low for m in BLOCK_MARKERS)


async def fetch_via_page(page, url):
    try:
        result = await asyncio.wait_for(page.evaluate(FETCH_JS, url),
                                        timeout=FETCH_TIMEOUT)
    except asyncio.TimeoutError:
        raise RuntimeError(f"fetch timeout {FETCH_TIMEOUT}s")
    except Exception as exc:
        name = type(exc).__name__
        if "TargetClosed" in name or "closed" in str(exc).lower():
            raise BrowserDied(str(exc)[:120])
        raise
    if not isinstance(result, dict) or "text" not in result:
        raise RuntimeError("fetch вернул неожиданный ответ")
    return result["status"], result["text"]


async def run_session(tasks, details, done, failed, tabs, dry_run, stats):
    """Одна сессия браузера. Возвращает причину остановки."""
    async with AsyncCamoufox(headless=True, i_know_what_im_doing=True) as browser:
        pages = [await browser.new_page() for _ in range(max(1, tabs))]

        resp = await pages[0].goto(HOME, wait_until="domcontentloaded",
                                   timeout=90000)
        status = resp.status if resp else None
        print(f"[warmup] главная: status={status}, вкладок={len(pages)}",
              flush=True)
        if status and status >= 400:
            raise BlockedError(f"главная отдала {status}")

        queue: asyncio.Queue = asyncio.Queue()
        for task in tasks:
            queue.put_nowait(task)

        lock = asyncio.Lock()
        state = {"stop": False, "blocked": False, "stop_reason": None}

        async def worker(page):
            while not state["stop"]:
                try:
                    row = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

                url = row.get("url") or ""
                row_pid = str(row.get("product_id") or "")
                try:
                    status, page_html = await fetch_via_page(page, url)
                    if looks_blocked(status, page_html):
                        raise BlockedError(f"status={status}")
                    item = parse_page(url, page_html)
                except BlockedError as exc:
                    async with lock:
                        state["blocked"] = True
                        state["stop"] = True
                        state["stop_reason"] = f"blocked: {exc}"
                        failed.append({"url": url, "product_id": row_pid,
                                       "error": f"blocked: {exc}",
                                       "at": datetime.now(timezone.utc).isoformat()})
                        if not dry_run:
                            await asyncio.to_thread(save_state, details, done, failed)
                    print(f"[blocked] {url} — сохранился, останавливаюсь",
                          flush=True)
                    return
                except BrowserDied as exc:
                    async with lock:
                        state["stop"] = True
                        state["stop_reason"] = f"browser died: {exc}"
                    print(f"[browser] {exc} — перезапуск сессии", flush=True)
                    return
                except Exception as exc:
                    async with lock:
                        stats["failed"] += 1
                        stats["err_streak"] += 1
                        stop_now = stats["err_streak"] >= ERR_STREAK_STOP
                        if stop_now:
                            state["stop"] = True
                            state["stop_reason"] = "too many errors"
                        failed.append({"url": url, "product_id": row_pid,
                                       "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                                       "at": datetime.now(timezone.utc).isoformat()})
                    print(f"[err] {url}: {type(exc).__name__}: {str(exc)[:90]}",
                          flush=True)
                    if stop_now:
                        if not dry_run:
                            async with lock:
                                await asyncio.to_thread(save_state, details, done, failed)
                        print(f"[stop] {ERR_STREAK_STOP} ошибок подряд — сохранился",
                              flush=True)
                        return
                    continue

                sku = item.get("sku") or ""
                code = url_code(url)
                candidate = str(sku or row_pid or code or "")
                mismatch = bool(
                    candidate and code and norm_id(candidate) != norm_id(code))
                if row_pid and sku and norm_id(row_pid) != norm_id(sku):
                    mismatch = True

                if not candidate:
                    async with lock:
                        stats["failed"] += 1
                        stats["err_streak"] += 1
                        failed.append({"url": url, "product_id": row_pid,
                                       "error": "не удалось определить product_id",
                                       "at": datetime.now(timezone.utc).isoformat()})
                    print(f"[no-id] {url} — не помечаю done", flush=True)
                    continue

                item["product_id"] = candidate
                item["url_code"] = code
                item["id_mismatch"] = mismatch

                if dry_run:
                    print(json.dumps(item, ensure_ascii=False)[:600], flush=True)
                    async with lock:
                        stats["ok"] += 1
                    continue

                if mismatch:
                    async with lock:
                        stats["mismatch"] += 1
                        stats["failed"] += 1
                        stats["err_streak"] += 1
                        failed.append({"url": url, "product_id": candidate,
                                       "error": f"ID mismatch: {candidate!r} vs {code!r} sku={sku!r}",
                                       "at": datetime.now(timezone.utc).isoformat()})
                    print(f"[mismatch] {candidate!r} vs {code!r} — {url}",
                          flush=True)
                    continue

                async with lock:
                    details[candidate] = item
                    done.add(candidate)
                    done.add(row_pid or code)
                    stats["ok"] += 1
                    stats["err_streak"] = 0
                    count = stats["ok"]

                if count % 25 == 0:
                    elapsed = max(1.0, time.time() - stats["started"])
                    rate = count / elapsed
                    left = queue.qsize()
                    eta = left / rate / 60 if rate else 0
                    print(f"[+] {count}/{stats['total']} ok, failed={stats['failed']} "
                          f"{rate:.1f}/s, ETA {eta:.0f} мин", flush=True)

                if count % CHECKPOINT_EVERY == 0:
                    async with lock:
                        await asyncio.to_thread(save_state, details, done, failed)

                await asyncio.sleep(random.uniform(PAUSE_MIN, PAUSE_MAX))

        await asyncio.gather(*(worker(p) for p in pages))

    return state.get("stop_reason")


async def async_main(args):
    products = load_json(SOURCE, [])
    details_list = load_json(DETAILS, [])
    details = {str(it.get("product_id")): it
               for it in details_list if it.get("product_id")}
    done = set(str(x) for x in load_json(DONE_FILE, []))
    print(f"[source] товаров: {len(products)}, деталей: {len(details)}, "
          f"done: {len(done)}", flush=True)

    tasks = build_tasks(products, details)
    if args.limit:
        tasks = tasks[:args.limit]
    print(f"[tasks] к дозагрузке: {len(tasks)} (tabs={args.tabs})", flush=True)
    if not tasks:
        print("[done] дозагружать нечего", flush=True)
        if not args.no_merge and not args.dry_run:
            merged = merge_source_from_details(details, do_write=True)
            print(f"[recovered] влито в базу: {merged}", flush=True)
        return 0

    failed = []
    stats = {"ok": 0, "failed": 0, "mismatch": 0, "err_streak": 0,
             "total": len(tasks), "started": time.time()}

    for session_no in range(1, MAX_SESSIONS + 1):
        if not tasks:
            break
        print(f"[session] №{session_no}, задач: {len(tasks)}", flush=True)
        try:
            reason = await run_session(tasks, details, done, failed,
                                       args.tabs, args.dry_run, stats)
        except BlockedError as exc:
            print(f"[blocked] {exc} — сохраняюсь и выхожу", flush=True)
            if not args.dry_run:
                save_state(details, done, failed)
            return 2
        except BrowserDied as exc:
            reason = f"browser died: {exc}"
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            reason = f"{type(exc).__name__}: {str(exc)[:120]}"

        if not args.dry_run:
            save_state(details, done, failed)

        if reason and reason.startswith("blocked"):
            print("[stop] сайт заблокировал — дальше только кулдаун", flush=True)
            return 2
        if reason == "too many errors":
            print("[stop] слишком много ошибок — сохранился", flush=True)
            return 2

        # dry-run — ровно одна порция, без пересборки полной очереди
        if args.dry_run:
            break

        # пересобираем очередь: часть могла не успеть, часть уже в done
        tasks = build_tasks(products, details)
        if args.limit:
            tasks = tasks[:args.limit]
        if not tasks:
            break
        print(f"[session] перезапуск: {reason or 'обрыв'}, "
              f"осталось {len(tasks)}", flush=True)
        await asyncio.sleep(30)

    if args.dry_run:
        print(f"[dry-run] ok={stats['ok']}, failed={stats['failed']}",
              flush=True)
        return 0

    save_state(details, done, failed)
    merged = 0
    if not args.no_merge:
        merged = merge_source_from_details(details, do_write=True)
    elapsed = time.time() - stats["started"]
    print(f"[recovered] влито в базу: {merged}", flush=True)
    print(f"[result] ok={stats['ok']}, failed={stats['failed']}, "
          f"mismatch={stats['mismatch']}, elapsed={elapsed/60:.1f} мин",
          flush=True)
    print(f"[result] details={len(details)}, done={len(done)}", flush=True)
    if failed:
        print(f"[result] ошибки: {len(failed)} -> {FAILED_FILE}", flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--tabs", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-merge", action="store_true")
    args = parser.parse_args()
    try:
        raise SystemExit(asyncio.run(async_main(args)))
    except KeyboardInterrupt:
        print("\n[stop] Ctrl+C — состояние сохранено чекпоинтами", flush=True)
        raise SystemExit(130)


if __name__ == "__main__":
    main()
