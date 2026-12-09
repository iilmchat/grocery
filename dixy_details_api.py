"""Дозагрузка деталей Dixy через внутренние JSON-эндпоинты.

Плейн-HTTP страниц после серии запросов отдаёт 403, а AJAX-эндпоинты при
этом живы:

1. `quickSearch` резолвит SKU (`xml_id`) во внутренний `id`;
2. `listing-json.php?block=product` отдаёт карточку по внутреннему `id`.

Скрипт последовательный (один воркер), пишет чекпоинты атомарно, не
помечает битые/несовпавшие строки как done и останавливается на первом
403/429. `breadcrumbs` берутся из каталога (`category_name`), потому что
API отдаёт только `section`; `reviews_count` API не отдаёт.

Запуск:
    python dixy_details_api.py --limit 3 --dry-run
    python dixy_details_api.py
    python dixy_details_api.py --pause-min 0.3 --pause-max 0.5
"""
import argparse
import html as html_lib
import http.client
import json
import os
import random
import re
import shutil
import ssl
import time
import urllib.parse
from datetime import datetime, timezone

SOURCE = "dixy_products.json"
DETAILS = "dixy_details.json"
DONE_FILE = "dixy_details_done.json"
FAILED_FILE = "dixy_details_api_failed.json"

TIMEOUT = 25
RETRIES = 3
CHECKPOINT_EVERY = 25
ERR_STREAK_STOP = 10
PAUSE_MIN, PAUSE_MAX = 0.3, 0.5

HOST = "dixy.ru"
RESOLVE_PATH = "/ajax/json.php?block=quickSearch&searchQuery={sku}"
DETAIL_PATH = "/ajax/listing-json.php?block=product&id={id}"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


class BlockedError(RuntimeError):
    """403/429: дальше долбить нельзя, сохраняемся и выходим."""


class NotFoundError(RuntimeError):
    """Товар не резолвится или карточки нет: ретраить бессмысленно."""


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


class Client:
    """Одно keep-alive соединение; при обрыве переподключается."""

    def __init__(self):
        self.conn = None

    def close(self):
        if self.conn is not None:
            try:
                self.conn.close()
            finally:
                self.conn = None

    def _connect(self):
        self.close()
        self.conn = http.client.HTTPSConnection(
            HOST, 443, timeout=TIMEOUT, context=CTX)

    def get(self, path):
        last_error = None
        for attempt in range(1, RETRIES + 1):
            if self.conn is None:
                self._connect()
            try:
                self.conn.request("GET", path, headers={
                    "User-Agent": UA,
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
                    "X-Requested-With": "XMLHttpRequest",
                    "Referer": "https://dixy.ru/",
                })
                resp = self.conn.getresponse()
                body = resp.read()
                status = resp.status
            except (http.client.HTTPException, OSError, TimeoutError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                self.close()
                if attempt < RETRIES:
                    time.sleep(2 * attempt)
                    continue
                raise RuntimeError(last_error)

            if status in (403, 429):
                raise BlockedError(f"HTTP {status}: "
                                   f"{body[:160].decode('utf-8', 'replace')}")
            if status == 404:
                raise NotFoundError(f"HTTP {status}")
            if status >= 500:
                last_error = f"HTTP {status}"
                self.close()
                if attempt < RETRIES:
                    time.sleep(5 * attempt)
                    continue
                raise RuntimeError(last_error)
            if status != 200:
                last_error = f"HTTP {status}"
                self.close()
                if attempt < RETRIES:
                    time.sleep(2 * attempt)
                    continue
                raise RuntimeError(last_error)

            try:
                return json.loads(body.decode("utf-8", "replace"))
            except (ValueError, UnicodeDecodeError) as exc:
                last_error = f"не JSON ({exc})"
                self.close()
                if attempt < RETRIES:
                    time.sleep(2 * attempt)
                    continue
                raise RuntimeError(last_error)
        raise RuntimeError(last_error or "unknown fetch error")


def parse_price(raw):
    if raw is None:
        return None
    try:
        value = float(str(raw).replace(",", ".").replace(" ", "").strip())
    except ValueError:
        return None
    return value if 5 <= value <= 1_000_000 else None


def parse_stores(raw):
    if raw is None:
        return None
    match = re.search(r"\d+", str(raw).replace("\xa0", " "))
    return int(match.group(0)) if match else None


def clean_text(value):
    if value is None:
        return None
    text = html_lib.unescape(str(value)).replace("\xa0", " ").strip()
    return text or None


def absolute_url(raw, fallback):
    raw = clean_text(raw)
    if raw and raw.startswith("/"):
        return "https://dixy.ru" + raw
    if raw and raw.startswith("http"):
        return raw
    return fallback


def breadcrumbs_for(row, element):
    for candidate in (row.get("category_name"), element.get("section")):
        text = clean_text(candidate)
        if text:
            return [text]
    return []


def resolve_sku(client, sku):
    payload = client.get(RESOLVE_PATH.format(sku=urllib.parse.quote(str(sku))))
    products = payload.get("products") or []
    match = next((p for p in products if str(p.get("xml_id")) == str(sku)), None)
    if not match or not match.get("id"):
        raise NotFoundError(f"нет точного xml_id={sku} в quickSearch "
                            f"(products={len(products)})")
    return str(match["id"])


def parse_detail(row, sku, element, properties):
    name = clean_text(element.get("title"))
    if not name:
        raise RuntimeError("карточка API без title")

    description = clean_text(properties.get("text")) or clean_text(element.get("text"))

    brand = element.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")
    brand = clean_text(brand)

    rating = element.get("rating")
    rating = str(rating) if rating is not None and str(rating).strip() else None

    return {
        "retailer": "dixy",
        "product_id": str(sku),
        "url": absolute_url(element.get("url"), row.get("url") or ""),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "description": description,
        "brand": brand,
        "sku": str(element.get("xml_id") or sku),
        "price": parse_price(element.get("priceSimple")),
        "price_currency": "RUB",
        "breadcrumbs": breadcrumbs_for(row, element),
        "stores_count": parse_stores(element.get("stock_quantity")),
        "rating": rating,
        "reviews_count": None,
    }


def build_tasks(products, details):
    tasks = []
    seen = set()
    for row in products:
        pid = str(row.get("product_id") or "")
        if not pid or pid in details or pid in seen:
            continue
        seen.add(pid)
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


def run(tasks, details, done, dry_run=False, pause_min=PAUSE_MIN,
        pause_max=PAUSE_MAX):
    state = {"stop": False, "blocked": False, "err_streak": 0,
             "ok": 0, "failed": 0, "mismatch": 0, "started": time.time()}
    failed_rows = []
    client = Client()

    def save_state():
        atomic_dump(list(details.values()), DETAILS, indent=2)
        atomic_dump(sorted(done), DONE_FILE, indent=None)
        if failed_rows:
            atomic_dump(failed_rows, FAILED_FILE, indent=2)

    def checkpoint():
        if not dry_run:
            save_state()

    try:
        for index, row in enumerate(tasks, 1):
            if state["stop"]:
                break
            sku = str(row.get("product_id") or "")
            try:
                internal_id = resolve_sku(client, sku)
                time.sleep(random.uniform(0.1, 0.2))
                payload = client.get(DETAIL_PATH.format(id=internal_id))
                element = payload.get("element") or {}
                properties = payload.get("properties") or {}
                if str(element.get("xml_id")) != sku:
                    raise RuntimeError(
                        f"ID mismatch: xml_id={element.get('xml_id')!r} sku={sku!r}")
                item = parse_detail(row, sku, element, properties)
            except BlockedError as exc:
                state["blocked"] = True
                state["stop"] = True
                state["failed"] += 1
                failed_rows.append({
                    "url": row.get("url"), "product_id": sku,
                    "error": f"blocked: {exc}",
                    "at": datetime.now(timezone.utc).isoformat(),
                })
                print(f"[blocked] {sku} — сохранился, останавливаюсь")
                break
            except NotFoundError as exc:
                state["failed"] += 1
                state["err_streak"] += 1
                failed_rows.append({
                    "url": row.get("url"), "product_id": sku,
                    "error": f"not found: {exc}",
                    "at": datetime.now(timezone.utc).isoformat(),
                })
                print(f"[404] {sku}: {exc}")
                if state["err_streak"] >= ERR_STREAK_STOP:
                    state["stop"] = True
                    print(f"[stop] {ERR_STREAK_STOP} ошибок подряд")
                continue
            except Exception as exc:
                state["failed"] += 1
                state["err_streak"] += 1
                failed_rows.append({
                    "url": row.get("url"), "product_id": sku,
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                    "at": datetime.now(timezone.utc).isoformat(),
                })
                print(f"[err] {sku}: {type(exc).__name__}: {str(exc)[:90]}")
                if state["err_streak"] >= ERR_STREAK_STOP:
                    state["stop"] = True
                    print(f"[stop] {ERR_STREAK_STOP} ошибок подряд — сохранился")
                continue

            state["ok"] += 1
            state["err_streak"] = 0
            if dry_run:
                print(json.dumps(item, ensure_ascii=False)[:700])
            else:
                details[sku] = item
                done.add(sku)

            if state["ok"] % 25 == 0:
                elapsed = max(1.0, time.time() - state["started"])
                rate = state["ok"] / elapsed
                left = len(tasks) - index
                print(f"[+] {state['ok']}/{len(tasks)} ok, failed={state['failed']} "
                      f"{rate:.1f}/s, ETA {left / rate / 60 if rate else 0:.0f} мин")
                checkpoint()

            if index < len(tasks):
                time.sleep(random.uniform(pause_min, pause_max))
    except KeyboardInterrupt:
        print("\n[stop] Ctrl+C — сохраняю состояние")
        checkpoint()
        raise
    finally:
        client.close()

    if not dry_run:
        checkpoint()
    return state, failed_rows, time.time() - state["started"]


def collect(args):
    products = load_json(SOURCE, [])
    details_list = load_json(DETAILS, [])
    details = {str(it.get("product_id")): it
               for it in details_list if it.get("product_id")}
    done = set(str(x) for x in load_json(DONE_FILE, []))
    print(f"[source] товаров: {len(products)}, деталей: {len(details)}, done: {len(done)}")

    if args.limit:
        tasks = build_tasks(products, details)[:args.limit]
    else:
        tasks = build_tasks(products, details)
    print(f"[tasks] к дозагрузке: {len(tasks)} (1 воркер, "
          f"пауза {args.pause_min}–{args.pause_max} с)")
    if not tasks:
        print("[done] дозагружать нечего")
        return 0

    if not args.dry_run:
        backup_inputs()

    state, failed_rows, elapsed = run(
        tasks, details, done, dry_run=args.dry_run,
        pause_min=args.pause_min, pause_max=args.pause_max)

    print(f"[result] ok={state['ok']}, failed={state['failed']}, "
          f"blocked={state['blocked']}, elapsed={elapsed / 60:.1f} мин")
    if not args.dry_run:
        print(f"[result] details={len(details)}, done={len(done)}")
    if failed_rows:
        print(f"[result] ошибки: {len(failed_rows)} -> {FAILED_FILE}")
    return 2 if state["blocked"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--pause-min", type=float, default=PAUSE_MIN,
                        help=f"минимальная пауза между товарами, сек "
                             f"(по умолчанию {PAUSE_MIN})")
    parser.add_argument("--pause-max", type=float, default=PAUSE_MAX,
                        help=f"максимальная пауза между товарами, сек "
                             f"(по умолчанию {PAUSE_MAX})")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.pause_min < 0 or args.pause_max < 0 or args.pause_min > args.pause_max:
        parser.error("нужно 0 <= --pause-min <= --pause-max")
    if args.dry_run and not args.limit:
        args.limit = 3
    try:
        return collect(args)
    except KeyboardInterrupt:
        print("\n[stop] Ctrl+C — состояние сохранено чекпоинтами")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
