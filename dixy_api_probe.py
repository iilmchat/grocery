"""Одна диагностическая проба внутреннего API Dixy.

Ничего не сохраняет и не меняет данные: делает ровно один запрос
`quickSearch` (по умолчанию) и печатает, что вернул Qrator. Если
резолв прошёл, с `--detail` добавит второй запрос — карточку товара.

Нужен, чтобы после паузы от блока проверить канал минимальной ценой:
`200` — API жив, `403` — ждём дальше, не долбя сайт.

Запуск:
    python dixy_api_probe.py
    python dixy_api_probe.py --sku 2000658893 --detail
"""
import argparse
import json
import ssl
import time
import urllib.error
import urllib.request

SOURCE = "dixy_products.json"
DETAILS = "dixy_details.json"
RESOLVE_URL = "https://dixy.ru/ajax/json.php?block=quickSearch&searchQuery={sku}"
DETAIL_URL = "https://dixy.ru/ajax/listing-json.php?block=product&id={id}"

TIMEOUT = 25
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


class BlockedError(RuntimeError):
    """403/429: канал закрыт, повторять сейчас нельзя."""


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def pick_sku(explicit=None):
    """SKU ещё не собранного товара — так проба не тратит свежий товар."""
    if explicit:
        return str(explicit)
    products = load_json(SOURCE, [])
    done = {str(it.get("product_id")) for it in load_json(DETAILS, [])
            if it.get("product_id")}
    for item in products:
        sku = item.get("product_id") or item.get("sku")
        if sku and str(sku) not in done:
            return str(sku)
    raise SystemExit("не нашёл SKU вне dixy_details.json; укажите --sku")


def fetch(url):
    t0 = time.time()
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://dixy.ru/",
        "Connection": "close",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX) as resp:
            body = resp.read()
            return resp.status, resp.headers, body, time.time() - t0
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return exc.code, exc.headers, body, time.time() - t0


def describe(status, headers, body, elapsed):
    server = headers.get("Server") if headers else None
    text = body.decode("utf-8", "replace")
    print(f"status={status} bytes={len(body)} elapsed={elapsed:.2f}s server={server!r}")
    if status == 403:
        print("blocked body:", text[:200].replace("\n", " | "))
        raise BlockedError(f"HTTP {status}")
    if status != 200:
        print("body_head:", text[:200].replace("\n", " | "))
        raise SystemExit(f"неожиданный HTTP {status}")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        print("body_head:", text[:200].replace("\n", " | "))
        raise SystemExit("ответ 200, но это не JSON")


def probe(sku, want_detail=False):
    print(f"[probe] sku={sku} resolve")
    payload = describe(*fetch(RESOLVE_URL.format(sku=sku)))
    products = payload.get("products") or []
    match = next((p for p in products if str(p.get("xml_id")) == str(sku)), None)
    print(f"[resolve] products={len(products)} exact_match={bool(match)}")
    if not match:
        print("[result] API ответил, но точного xml_id нет — товар мог выбыть")
        return 0
    print(f"[resolve] id={match.get('id')} title={match.get('title')!r} "
          f"price={match.get('priceSimple')}")
    if not want_detail:
        print("[result] ok (resolve)")
        return 0
    internal_id = match.get("id")
    print(f"[probe] id={internal_id} detail")
    data = describe(*fetch(DETAIL_URL.format(id=internal_id)))
    element = data.get("element") or {}
    print(f"[detail] xml_id={element.get('xml_id')} title={element.get('title')!r} "
          f"brand={element.get('brand')!r} price={element.get('priceSimple')}")
    print(f"[detail] keys={sorted(data)}")
    print("[result] ok (resolve + detail)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sku", help="SKU для пробы (по умолчанию — ещё не собранный)")
    parser.add_argument("--detail", action="store_true",
                        help="после резолва запросить и карточку товара")
    args = parser.parse_args()
    try:
        return probe(pick_sku(args.sku), args.detail)
    except BlockedError:
        print("[result] blocked; повторить пробу не раньше чем через 2–3 часа")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
