"""Справочники «ID категории → человекочитаемое название».

Магнит: webgate-поиск возвращает объект `category` с полем `title` для
запрошенного `categories: [id]` — одного запроса на категорию достаточно.

Твой дом: числовые `sectionId` остались от старого API, который сейчас
отдаёт 404. Название берём из JSON-LD `BreadcrumbList` карточки товара:
у каждого раздела есть товар в выгрузке, поэтому хватает одного запроса
на раздел (с запасными товарами на случай 404).

Результат — JSON-файлы `category_names_<chain>.json`, которые читает
`export_catalog_desk.py`. Скрипт можно запускать повторно: уже найденные
названия сохраняются и не запрашиваются заново.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
MAGNIT_PRODUCTS = ROOT / "magnit_products.json"
TVOYDOM_PRODUCTS = ROOT / "tvoydom_products.json"

MAGNIT_API = "https://magnit.ru/webgate/v2/goods/search"
MAGNIT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"),
    "Accept": "application/json",
    "Content-Type": "application/json",
    "X-Client-Name": "magnit",
    "X-Device-Platform": "Web",
    "X-App-Version": "2026.11.27-12.47",
    "X-Platform-Version": "Chrome/131",
    "X-Device-ID": "recon-device-001",
    "X-Device-Tag": "disabled",
}
TVOYDOM_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"),
}
# Разделы, чьи карточки удалены с сайта (страницы отдают 404): алкоголь
# больше не продаётся, поэтому названия восстановлены по товарам раздела.
TVOYDOM_MANUAL = {
    "7079": "Продукты / Вино",
    "7472": "Продукты / Игристое вино и шампанское",
    "7473": "Продукты / Виски",
    "7474": "Продукты / Водка",
    "7475": "Продукты / Ром",
    "7476": "Продукты / Ликёры",
    "7477": "Продукты / Пиво",
    "7080": "Продукты / Коньяк и арманьяк",
    "7485": "Продукты / Текила и мескаль",
}
BREADCRUMB_RE = re.compile(
    r'<script type="application/ld\+json">\{"@context":"https://schema.org",'
    r'"@type":"BreadcrumbList".*?</script>',
    re.S,
)


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def magnit_title(session: requests.Session, cid: str) -> str | None:
    body = {
        "pagination": {"limit": 1, "offset": 0},
        "sort": {"order": "desc", "type": "popularity"},
        "storeCode": "992301",
        "storeType": "dostavka",
        "catalogType": "2",
        "term": "",
        "categories": [int(cid)],
    }
    for attempt in range(4):
        try:
            r = session.post(MAGNIT_API, json=body, timeout=40)
            if r.status_code == 200:
                cat = r.json().get("category") or {}
                title = cat.get("title")
                if title:
                    return str(title).strip()
                return None
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
        except requests.RequestException:
            time.sleep(1.5 * (attempt + 1))
    return None


def build_magnit(out: Path, workers: int) -> None:
    products = load_json(MAGNIT_PRODUCTS, [])
    ids = sorted({str(p.get("category_id")) for p in products
                  if p.get("category_id") not in (None, "")}, key=lambda x: int(x))
    names = load_json(out, {})
    todo = [cid for cid in ids if cid not in names]
    print(f"[magnit] категорий: {len(ids)}, уже есть: {len(names)}, осталось: {len(todo)}")
    session = requests.Session()
    session.headers.update(MAGNIT_HEADERS)
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(magnit_title, session, cid): cid for cid in todo}
        for done, fut in enumerate(as_completed(futures), 1):
            cid = futures[fut]
            try:
                title = fut.result()
            except Exception as exc:  # noqa: BLE001
                title = None
                print(f"[magnit] {cid}: ошибка {exc}", file=sys.stderr)
            if title:
                names[cid] = title
            else:
                failed.append(cid)
            if done % 50 == 0:
                save_json(out, names)
                print(f"[magnit] {done}/{len(todo)}")
    save_json(out, names)
    print(f"[magnit] готово: {len(names)}; без названия: {len(failed)}")
    if failed:
        print("[magnit] не найдены:", ", ".join(failed[:20]))


def breadcrumb_label(html: str) -> str | None:
    m = BREADCRUMB_RE.search(html)
    if not m:
        return None
    raw = m.group(0).split(">", 1)[1].rsplit("<", 1)[0]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    names = [str(x.get("name") or "").strip() for x in data.get("itemListElement", [])]
    names = [n for n in names if n and n.lower() != "главная"]
    return " / ".join(names) if names else None


def tvoydom_label(session: requests.Session, codes: list[str]) -> tuple[str | None, str | None]:
    for code in codes[:20]:
        url = f"https://tvoydom.ru/catalog/{code}/"
        for attempt in range(3):
            try:
                r = session.get(url, timeout=45)
                if r.status_code == 200:
                    label = breadcrumb_label(r.text)
                    if label:
                        return label, code
                    break
                if r.status_code == 404:
                    break
                time.sleep(1.2 * (attempt + 1))
            except requests.RequestException:
                time.sleep(1.2 * (attempt + 1))
    return None, None


def build_tvoydom(out: Path, workers: int) -> None:
    products = load_json(TVOYDOM_PRODUCTS, [])
    by_section: dict[str, list[str]] = {}
    for p in products:
        sid = p.get("category_id")
        code = p.get("code")
        if sid is None or not code:
            continue
        bucket = by_section.setdefault(str(sid), [])
        if code not in bucket:
            bucket.append(code)
    names = load_json(out, {})
    for sid, label in TVOYDOM_MANUAL.items():
        names.setdefault(sid, label)
    todo = [sid for sid in by_section if sid not in names]
    print(f"[tvoydom] разделов: {len(by_section)}, уже есть: {len(names)}, осталось: {len(todo)}")
    session = requests.Session()
    session.headers.update(TVOYDOM_HEADERS)
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {}
        for sid in todo:
            codes = by_section[sid]
            if len(codes) > 20:
                step = max(1, len(codes) // 20)
                codes = codes[::step][:20]
            futures[ex.submit(tvoydom_label, session, codes)] = sid
        for done, fut in enumerate(as_completed(futures), 1):
            sid = futures[fut]
            try:
                label, code = fut.result()
            except Exception as exc:  # noqa: BLE001
                label, code = None, None
                print(f"[tvoydom] {sid}: ошибка {exc}", file=sys.stderr)
            if label:
                names[sid] = label
            else:
                failed.append(sid)
            if done % 50 == 0:
                save_json(out, names)
                print(f"[tvoydom] {done}/{len(todo)}")
    save_json(out, names)
    print(f"[tvoydom] готово: {len(names)}; без названия: {len(failed)}")
    if failed:
        print("[tvoydom] не найдены:", ", ".join(failed[:20]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chain", choices=("magnit", "tvoydom"), required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or ROOT / f"category_names_{args.chain}.json"
    if args.chain == "magnit":
        build_magnit(out, args.workers)
    else:
        build_tvoydom(out, args.workers)
    print("файл:", out)


if __name__ == "__main__":
    main()
