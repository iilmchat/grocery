"""Дозагрузка деталей Dixy по обычному HTTP (без Camoufox).

Страница товара Dixy отдаёт полный JSON-LD Product в сыром HTML.
Скрипт докачивает только отсутствующие детали, пишет чекпоинты атомарно,
не помечает битые/несовпавшие строки как done и в конце вливает
восстановленные product_id в dixy_products.json.

Запуск:
    python dixy_details_http.py --limit 5 --dry-run
    python dixy_details_http.py
    python dixy_details_http.py --workers 1 --pause-min 0.8 --pause-max 1.2
"""
import argparse
import asyncio
import html as html_lib
import json
import os
import random
import re
import shutil
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

SOURCE = "dixy_products.json"
DETAILS = "dixy_details.json"
DONE_FILE = "dixy_details_done.json"
FAILED_FILE = "dixy_details_http_failed.json"

WORKERS = 5
TIMEOUT = 25
RETRIES = 3
CHECKPOINT_EVERY = 100
ERR_STREAK_STOP = 10
PAUSE_MIN, PAUSE_MAX = 0.25, 0.6

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


class BlockedError(RuntimeError):
    """403/429/капча: дальше долбить нельзя, сохраняемся и выходим."""


class NotFoundError(RuntimeError):
    """404: товара нет, ретраить бессмысленно."""


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def atomic_dump(obj, path, indent=2):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def url_code(url):
    tail = (url or "").rstrip("/").split("/")[-1]
    m = re.search(r"-([^-]+)$", tail)
    return m.group(1) if m else None


def norm_id(value):
    """ЦТ0037142 и tst0037142 — один и тот же код для сверки с URL."""
    return str(value or "").replace("ЦТ", "TST").replace("цт", "TST").upper()


def _find_product(entry):
    if isinstance(entry, list):
        for item in entry:
            found = _find_product(item)
            if found:
                return found
        return None
    if not isinstance(entry, dict):
        return None
    typ = entry.get("@type")
    if typ == "Product" or (isinstance(typ, list) and "Product" in typ):
        return entry
    graph = entry.get("@graph")
    if isinstance(graph, list):
        for item in graph:
            found = _find_product(item)
            if found:
                return found
    return None


def parse_ld_product(page_html):
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        page_html, re.S | re.I)
    for block in blocks:
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            continue
        product = _find_product(data)
        if product:
            return product
    return None


def parse_price(raw):
    if raw is None:
        return None
    try:
        value = float(str(raw).replace(",", ".").strip())
    except ValueError:
        return None
    return value if 5 <= value <= 1_000_000 else None


def parse_breadcrumbs(page_html, product_name):
    names = re.findall(r'itemProp=["\']name["\']\s*>([^<]+)</span>',
                       page_html, re.I)
    if not names:
        return None
    crumbs = [html_lib.unescape(x).replace("\xa0", " ").strip() for x in names]
    crumbs = [x for x in crumbs if x]
    if len(crumbs) >= 2 and crumbs[0].lower() == "главная":
        crumbs = crumbs[1:]
    if len(crumbs) >= 1 and crumbs[0].lower() == "каталог":
        crumbs = crumbs[1:]
    if crumbs and product_name and crumbs[-1].strip() == product_name.strip():
        crumbs = crumbs[:-1]
    return crumbs or None


def fetch_html(url):
    last_error = None
    for attempt in range(1, RETRIES + 1):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "ru-RU,ru;q=0.9",
        })
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    body = gzip.decompress(body)
                text = body.decode("utf-8", "replace")
            low = text.lower()
            if any(marker in low for marker in (
                    "smartcaptcha", "я не робот", "подтвердите, что вы не робот")):
                raise BlockedError("в HTML капча")
            return text
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code}"
            if exc.code in (403, 429):
                raise BlockedError(last_error)
            if exc.code == 404:
                raise NotFoundError(last_error)
            if 500 <= exc.code < 600 and attempt < RETRIES:
                time.sleep(5 * attempt)
                continue
            raise RuntimeError(last_error)
        except urllib.error.URLError as exc:
            last_error = f"URLError: {exc.reason}"
            if attempt < RETRIES:
                time.sleep(5 * attempt)
                continue
        except TimeoutError:
            last_error = "timeout"
            if attempt < RETRIES:
                time.sleep(5 * attempt)
                continue
    raise RuntimeError(last_error or "unknown fetch error")


def parse_page(url, page_html):
    product = parse_ld_product(page_html)
    if not product:
        raise RuntimeError("нет Product в ld+json")

    name = html_lib.unescape(product.get("name") or "").strip()
    if not name:
        raise RuntimeError("ld+json есть, имени нет")

    description = html_lib.unescape((product.get("description") or "").strip()) or None
    brand = product.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")
    offers = product.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}

    rating = product.get("aggregateRating") or {}
    stores_match = re.search(r"В наличии в\s+(\d+)\s+магазин", page_html)
    data_id_match = re.search(r'data-id=["\'](\d+)["\']', page_html)
    data_xml_match = re.search(r'data-xml=["\']([^"\']+)["\']', page_html)

    return {
        "retailer": "dixy",
        "url": url,
        "name": name,
        "description": description,
        "brand": brand,
        "sku": str(product.get("sku") or "") or None,
        "price": parse_price(offers.get("price")),
        "price_currency": offers.get("priceCurrency"),
        "breadcrumbs": parse_breadcrumbs(page_html, name),
        "stores_count": int(stores_match.group(1)) if stores_match else None,
        "rating": (str(rating.get("ratingValue"))
                   if rating.get("ratingValue") is not None else None),
        "reviews_count": (int(rating.get("reviewCount"))
                          if rating.get("reviewCount") is not None else None),
        "internal_id": data_id_match.group(1) if data_id_match else None,
        "data_xml": (html_lib.unescape(data_xml_match.group(1))
                     if data_xml_match else None),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


def build_tasks(products, details):
    details_urls = {str(it.get("url")) for it in details.values() if it.get("url")}
    tasks = []
    seen_urls = set()
    for row in products:
        url = row.get("url") or ""
        pid = str(row.get("product_id") or "")
        if not url or url in seen_urls:
            continue
        if pid and pid in details:
            continue
        if url in details_urls:
            continue
        seen_urls.add(url)
        tasks.append(row)
    return tasks


def backup_inputs():
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = f"backup_{stamp}"
    os.makedirs(backup_dir, exist_ok=True)
    for path in (SOURCE, DETAILS, DONE_FILE):
        if os.path.exists(path):
            shutil.copy2(path, os.path.join(backup_dir, path))
    print(f"[backup] {backup_dir}")
    return backup_dir


def merge_source_from_details(details, do_write=True):
    rows = load_json(SOURCE, [])
    by_url = {it.get("url"): it for it in details.values() if it.get("url")}
    merged = 0
    for row in rows:
        if row.get("product_id"):
            continue
        found = by_url.get(row.get("url"))
        if found and found.get("product_id"):
            row["product_id"] = str(found["product_id"])
            merged += 1
    if merged and do_write:
        atomic_dump(rows, SOURCE)
    return merged


async def run(tasks, details, done, workers, dry_run=False,
              pause_min=PAUSE_MIN, pause_max=PAUSE_MAX):
    queue: asyncio.Queue = asyncio.Queue()
    for task in tasks:
        queue.put_nowait(task)

    lock = asyncio.Lock()
    state = {
        "stop": False,
        "blocked": False,
        "err_streak": 0,
        "ok": 0,
        "failed": 0,
        "mismatch": 0,
        "started": time.time(),
    }
    failed_rows = []
    recovered = {}

    def save_state():
        atomic_dump(list(details.values()), DETAILS, indent=2)
        atomic_dump(sorted(done), DONE_FILE, indent=None)
        if failed_rows:
            atomic_dump(failed_rows, FAILED_FILE, indent=2)

    async def checkpoint(force=False):
        async with lock:
            if dry_run:
                return
            if force or state["ok"] % CHECKPOINT_EVERY == 0:
                await asyncio.to_thread(save_state)

    async def worker(worker_id):
        while not state["stop"]:
            try:
                row = queue.get_nowait()
            except asyncio.QueueEmpty:
                return

            url = row.get("url") or ""
            row_pid = str(row.get("product_id") or "")
            try:
                page_html = await asyncio.to_thread(fetch_html, url)
                item = parse_page(url, page_html)
            except BlockedError as exc:
                async with lock:
                    state["blocked"] = True
                    state["stop"] = True
                    state["failed"] += 1
                    failed_rows.append({
                        "url": url, "product_id": row_pid,
                        "error": f"blocked: {exc}",
                        "at": datetime.now(timezone.utc).isoformat(),
                    })
                    if not dry_run:
                        await asyncio.to_thread(save_state)
                print(f"[blocked] {url} — сохранился, останавливаюсь")
                return
            except NotFoundError as exc:
                async with lock:
                    state["failed"] += 1
                    state["err_streak"] += 1
                    failed_rows.append({
                        "url": url, "product_id": row_pid,
                        "error": f"not found: {exc}",
                        "at": datetime.now(timezone.utc).isoformat(),
                    })
                print(f"[404] {url}")
                if state["err_streak"] >= ERR_STREAK_STOP:
                    state["stop"] = True
                continue
            except Exception as exc:
                async with lock:
                    state["failed"] += 1
                    state["err_streak"] += 1
                    failed_rows.append({
                        "url": url, "product_id": row_pid,
                        "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                        "at": datetime.now(timezone.utc).isoformat(),
                    })
                    stop_now = state["err_streak"] >= ERR_STREAK_STOP
                    if stop_now:
                        state["stop"] = True
                print(f"[err] {url}: {type(exc).__name__}: {str(exc)[:90]}")
                if stop_now:
                    async with lock:
                        if not dry_run:
                            await asyncio.to_thread(save_state)
                    print(f"[stop] {ERR_STREAK_STOP} ошибок подряд — сохранился")
                    return
                continue

            sku = item.get("sku") or ""
            candidate = str(sku or row_pid or url_code(url) or "")
            code = url_code(url)
            id_mismatch = False
            if candidate and code and norm_id(candidate) != norm_id(code):
                id_mismatch = True
            if row_pid and sku and norm_id(row_pid) != norm_id(sku):
                id_mismatch = True

            if not candidate:
                async with lock:
                    state["failed"] += 1
                    state["err_streak"] += 1
                    failed_rows.append({
                        "url": url, "product_id": row_pid,
                        "error": "не удалось определить product_id",
                        "at": datetime.now(timezone.utc).isoformat(),
                    })
                print(f"[no-id] {url} — не помечаю done")
                continue

            item["product_id"] = candidate
            item["url_code"] = code
            item["id_mismatch"] = id_mismatch

            if dry_run:
                print(json.dumps(item, ensure_ascii=False)[:700])
                async with lock:
                    state["ok"] += 1
                continue

            if id_mismatch:
                async with lock:
                    state["mismatch"] += 1
                    state["failed"] += 1
                    state["err_streak"] += 1
                    failed_rows.append({
                        "url": url, "product_id": candidate,
                        "error": f"ID mismatch: id={candidate!r} url_code={code!r} sku={sku!r}",
                        "at": datetime.now(timezone.utc).isoformat(),
                    })
                print(f"[mismatch] {candidate!r} vs {code!r} — {url}")
                continue

            # в файл пишем только поля документированной схемы;
            # internal_id/data_xml/url_code/id_mismatch — диагностика прогона
            for extra in ("internal_id", "data_xml", "url_code", "id_mismatch"):
                item.pop(extra, None)

            async with lock:
                details[candidate] = item
                done.add(candidate)
                state["ok"] += 1
                state["err_streak"] = 0
                state["failed"] = max(0, state["failed"])
                if not row_pid:
                    recovered[url] = candidate
                count = state["ok"]

            if count % 25 == 0:
                elapsed = max(1.0, time.time() - state["started"])
                rate = count / elapsed
                left = queue.qsize()
                eta_min = (left / rate / 60) if rate else 0
                print(f"[+] {count}/{len(tasks)} ok, failed={state['failed']} "
                      f"{rate:.1f}/s, ETA {eta_min:.0f} мин")

            if count % CHECKPOINT_EVERY == 0:
                await checkpoint(force=True)

            await asyncio.sleep(random.uniform(pause_min, pause_max))

    started = time.time()
    await asyncio.gather(*(worker(i) for i in range(workers)))
    if not dry_run:
        await checkpoint(force=True)
    elapsed = time.time() - started
    return state, failed_rows, recovered, elapsed


async def async_main(args):
    products = load_json(SOURCE, [])
    details_list = load_json(DETAILS, [])
    details = {str(it.get("product_id")): it
               for it in details_list if it.get("product_id")}
    done = set(str(x) for x in load_json(DONE_FILE, []))
    print(f"[source] товаров: {len(products)}, деталей: {len(details)}, done: {len(done)}")

    tasks = build_tasks(products, details)
    if args.limit:
        tasks = tasks[:args.limit]
    print(f"[tasks] к дозагрузке: {len(tasks)} (workers={args.workers}, "
          f"пауза {args.pause_min}–{args.pause_max} с)")
    if not tasks:
        print("[done] дозагружать нечего")
        if not args.no_merge:
            merged = merge_source_from_details(details, do_write=not args.dry_run)
            print(f"[recovered] влито в базу: {merged}")
        return 0

    if not args.dry_run:
        backup_inputs()

    state, failed_rows, recovered, elapsed = await run(
        tasks, details, done, args.workers, dry_run=args.dry_run,
        pause_min=args.pause_min, pause_max=args.pause_max)

    if args.dry_run:
        print(f"[dry-run] ok={state['ok']}, failed={state['failed']}, "
              f"elapsed={elapsed:.1f}s")
        return 0

    merged = 0
    if not args.no_merge:
        merged = merge_source_from_details(details, do_write=True)
    print(f"[recovered] ID со страниц: {len(recovered)}, влито в базу: {merged}")
    print(f"[result] ok={state['ok']}, failed={state['failed']}, "
          f"mismatch={state['mismatch']}, blocked={state['blocked']}, "
          f"elapsed={elapsed/60:.1f} мин")
    print(f"[result] details={len(details)}, done={len(done)}")
    if failed_rows:
        print(f"[result] ошибки: {len(failed_rows)} -> {FAILED_FILE}")
    return 2 if state["blocked"] else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=WORKERS)
    parser.add_argument("--pause-min", type=float, default=PAUSE_MIN,
                        help=f"минимальная пауза между товарами, сек (по умолчанию {PAUSE_MIN})")
    parser.add_argument("--pause-max", type=float, default=PAUSE_MAX,
                        help=f"максимальная пауза между товарами, сек (по умолчанию {PAUSE_MAX})")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-merge", action="store_true")
    args = parser.parse_args()
    if args.pause_min < 0 or args.pause_max < 0 or args.pause_min > args.pause_max:
        parser.error("нужно 0 <= --pause-min <= --pause-max")
    try:
        raise SystemExit(asyncio.run(async_main(args)))
    except KeyboardInterrupt:
        print("\n[stop] Ctrl+C — состояние сохранено чекпоинтами")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
