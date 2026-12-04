"""Экспорт выгрузок grocery в формат Catalog Desk Export v2.

Catalog Desk (`D:\\Temp\\catalog-desk`) принимает JSON вида
`{schema_version, chain, source, collection_mode, captured_at, source_url,
store, category, products}`. Для API-снимков используется ветка
`row_from_api_product()`: у товара читаются `id`, `name`, `prices.current`,
`prices.regular`, `prices.discount`, `image_links`, `url`.

Скрипт не обращается к сайтам: он только нормализует уже собранные
`*_products.json` и раскладывает их по папкам `catalog_desk_out/<chain>/`.
Один файл — одна верхнеуровневая категория, чтобы Catalog Desk сохранил
разрезы каталога.

Запуск:
    python export_catalog_desk.py
    python export_catalog_desk.py --chains magnit,tvoydom --out D:\\Temp\\catalog-desk\\_incoming
    python export_catalog_desk.py --single-file          # один файл на сеть
    python export_catalog_desk.py --include-no-price     # включить товары без цены
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = BASE_DIR / "catalog_desk_out"

# chain — идентификатор сети в Catalog Desk (5ka уже существует).
# file — локальная выгрузка grocery.
# price_mode:
#   current_old  — price = текущая, old_price = обычная (auchan, verny, magnit, tvoydom, globus);
#   promo_regular — price = обычная, promo_price = акционная (chizhik);
#   range         — price_min = текущая, price_old = обычная (dixy, perekrestok, 5ka).
CHAIN_SPECS: dict[str, dict] = {
    "auchan": {
        "title": "Ашан", "file": "auchan_products.json", "chain": "auchan",
        "domain": "www.auchan.ru", "match": ["auchan.ru", "www.auchan.ru"],
        "sap": "ONLINE", "source": "auchan.ru-api-snapshot", "price_mode": "current_old",
    },
    "globus": {
        "title": "Глобус", "file": "globus_products.json", "chain": "globus",
        "domain": "online.globus.ru", "match": ["globus.ru", "online.globus.ru"],
        "sap": "ONLINE", "source": "globus.ru-api-snapshot", "price_mode": "current_old",
    },
    "dixy": {
        "title": "Дикси", "file": "dixy_products.json", "chain": "dixy",
        "domain": "dixy.ru", "match": ["dixy.ru", "www.dixy.ru"],
        "sap": "ONLINE", "source": "dixy.ru-dom-snapshot", "price_mode": "range",
    },
    "chizhik": {
        "title": "Чижик", "file": "chizhik_products.json", "chain": "chizhik",
        "domain": "chizhik.club", "match": ["chizhik.club"],
        "sap": "HBBN", "source": "chizhik.club-api-snapshot", "price_mode": "promo_regular",
    },
    "verny": {
        "title": "Верный", "file": "verno_products.json", "chain": "verny",
        "domain": "verno-dostavka.ru", "match": ["verno-dostavka.ru"],
        "sap": "ONLINE", "source": "verno-dostavka.ru-api-snapshot", "price_mode": "current_old",
    },
    "magnit": {
        "title": "Магнит", "file": "magnit_products.json", "chain": "magnit",
        "domain": "magnit.ru", "match": ["magnit.ru", "www.magnit.ru"],
        "sap": "992301", "source": "magnit.ru-api-snapshot", "price_mode": "current_old",
    },
    "tvoydom": {
        "title": "Твой дом", "file": "tvoydom_products.json", "chain": "tvoydom",
        "domain": "tvoydom.ru", "match": ["tvoydom.ru"],
        "sap": "ONLINE", "source": "tvoydom.ru-api-snapshot", "price_mode": "current_old",
    },
    "pyaterochka": {
        "title": "Пятёрочка", "file": "pyaterochka_products.json", "chain": "5ka",
        "domain": "5ka.ru", "match": ["5ka.ru", "www.5ka.ru"],
        "sap": "35XY", "source": "5ka.ru-api-snapshot", "price_mode": "range",
    },
    "perekrestok": {
        "title": "Перекрёсток", "file": "perekrestok_products.json", "chain": "perekrestok",
        "domain": "www.perekrestok.ru", "match": ["perekrestok.ru", "www.perekrestok.ru"],
        "sap": "XSEO", "source": "perekrestok.ru-api-snapshot", "price_mode": "range",
    },
}


def to_price(value) -> float | None:
    """Привести цену к float; пустые строки, мусор и неположительные → None."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        price = float(value)
    else:
        text = str(value).replace("\u00a0", "").replace(" ", "").replace(",", ".")
        try:
            price = float(text)
        except ValueError:
            return None
    # 0 ₽ — это отсутствие цены, а не бесплатный товар.
    return price if price > 0 else None


def prices_for(mode: str, item: dict) -> tuple[float | None, float | None, float | None]:
    """Вернуть (текущая, обычная, акционная) в рублях."""
    if mode == "promo_regular":
        regular = to_price(item.get("price"))
        current = to_price(item.get("promo_price")) or regular
    elif mode == "range":
        current = to_price(item.get("price_min"))
        regular = to_price(item.get("price_old"))
    else:  # current_old
        current = to_price(item.get("price"))
        regular = to_price(item.get("old_price"))
    if current is None:
        current = regular
    promo = None
    if regular is not None and current is not None and current < regular:
        promo = current
    else:
        regular = None
    return current, regular, promo


# Сети, у которых категории в выгрузке — числовые ID. Справочники создаёт
# build_category_names.py; без файла экспорт работает как раньше.
CATEGORY_NAME_FILES = {
    "magnit": BASE_DIR / "category_names_magnit.json",
    "tvoydom": BASE_DIR / "category_names_tvoydom.json",
}
_CATEGORY_NAMES: dict[str, dict[str, str]] = {}


def category_names(chain: str) -> dict[str, str]:
    if chain not in _CATEGORY_NAMES:
        path = CATEGORY_NAME_FILES.get(chain)
        names: dict[str, str] = {}
        if path and path.exists():
            names = json.loads(path.read_text(encoding="utf-8"))
        _CATEGORY_NAMES[chain] = names
    return _CATEGORY_NAMES[chain]


def category_path(item: dict) -> list[str]:
    path = item.get("category_path")
    if isinstance(path, list):
        return [str(x) for x in path if x]
    return []


def category_label(item: dict) -> str:
    path = category_path(item)
    if path:
        return " / ".join(path)
    raw = str(
        item.get("category_name")
        or item.get("category_slug")
        or item.get("category_id")
        or "каталог"
    )
    names = category_names(str(item.get("retailer") or ""))
    if names and raw.isdigit():
        return names.get(raw, "Прочее")
    return raw


def top_category(item: dict) -> str:
    path = category_path(item)
    if path:
        # «Акции» — витрина, а не раздел каталога: берём следующий уровень,
        # иначе тысячи товаров разных категорий сливаются в один файл.
        if path[0] == "Акции" and len(path) > 1:
            return path[1]
        return path[0]
    label = category_label(item)
    # Справочник Магнита/Твоего дома может хранить полный путь
    # «Продукты / Вино»: в файл кладём по верхнему уровню, как у category_path.
    return label.split(" / ")[0] if " / " in label else label


def slugify(value: str) -> str:
    text = re.sub(r"[^\w.-]+", "-", str(value), flags=re.UNICODE).strip("-")
    return (text or "category")[:80]


def load_items(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(payload, dict):
        for key in ("products", "items", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
        return list(payload.values())
    return payload


def url_matches(url: str | None, domains: list[str]) -> bool:
    if not url:
        return False
    text = str(url).lower()
    return any(f"//{d}/" in text or f"//{d}." in text or text.startswith(f"https://{d}") for d in domains)


def resolve_sap(spec: dict, items: list[dict]) -> str:
    """SAP из данных (store_code/store_id), иначе значение по умолчанию."""
    for key in ("store_code", "store_id"):
        values = [str(x.get(key)).strip() for x in items if x.get(key)]
        if values:
            return Counter(values).most_common(1)[0][0]
    return spec["sap"]


def normalize(spec: dict, item: dict, include_no_price: bool) -> tuple[dict | None, str | None, str]:
    """Преобразовать запись grocery в товар Export v2.

    Возвращает (товар, причина пропуска, верхнеуровневая категория).
    """
    plu = str(item.get("product_id") or "").strip()
    if not plu:
        return None, "no_plu", "каталог"
    current, regular, promo = prices_for(spec["price_mode"], item)
    if current is None and not include_no_price:
        return None, "no_price", "каталог"
    url = item.get("url")
    if url and not url_matches(url, spec["match"]):
        url = None
    image = item.get("image_url")
    product = {
        "id": plu,
        "name": item.get("name") or plu,
        "prices": {"current": current, "regular": regular, "discount": promo},
        "image_links": [image] if image else [],
        "url": url,
        "category": category_label(item),
    }
    for source_key, target_key in (
        ("brand", "brand"),
        ("uom", "uom"),
        ("weight_text", "weight_text"),
        ("in_stock", "in_stock"),
        ("barcodes", "barcodes"),
    ):
        if item.get(source_key) not in (None, "", []):
            product[target_key] = item[source_key]
    return product, None, top_category(item)


def captured_at(items: list[dict]) -> str:
    values = [str(x.get("scraped_at")) for x in items if x.get("scraped_at")]
    return max(values) if values else datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_chain(key: str, spec: dict, out_root: Path, single_file: bool,
                include_no_price: bool, limit: int | None) -> dict:
    source_path = BASE_DIR / spec["file"]
    if not source_path.exists():
        return {"chain": spec["chain"], "status": "missing", "file": spec["file"]}

    raw = load_items(source_path)
    if limit:
        raw = raw[:limit]
    sap = resolve_sap(spec, raw)
    captured = captured_at(raw)

    products: dict[str, tuple[dict, str]] = {}
    skipped = Counter()
    for item in raw:
        product, reason, top = normalize(spec, item, include_no_price)
        if reason:
            skipped[reason] += 1
            continue
        # Один PLU — одна карточка; при дублях оставляем первую.
        products.setdefault(product["id"], (product, top))

    groups: dict[str, list[dict]] = defaultdict(list)
    for product, top in products.values():
        groups["каталог" if single_file else top].append(product)

    chain_dir = out_root / spec["chain"]
    chain_dir.mkdir(parents=True, exist_ok=True)
    # Убираем прошлый снимок этой сети, чтобы не смешивать старые категории.
    for old in chain_dir.glob("*.json"):
        old.unlink()
    files = []
    for category, items in sorted(groups.items(), key=lambda kv: str(kv[0])):
        payload = {
            "schema_version": 2,
            "chain": spec["chain"],
            "source": spec["source"],
            "collection_mode": "api-snapshot",
            "captured_at": captured,
            "source_url": f"https://{spec['domain']}/",
            "category": category,
            "store": {"sap_code": sap, "name": spec["title"]},
            "products": items,
        }
        # Суффикс из хеша защищает от коллизий после slugify (например,
        # «Мясо / Птица» и «Мясо-Птица» дают одинаковый slug).
        suffix = hashlib.sha1(str(category).encode("utf-8")).hexdigest()[:8]
        path = chain_dir / f"{slugify(category)}-{suffix}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        files.append({"file": str(path.relative_to(out_root)), "category": category,
                      "products": len(items), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})

    return {
        "chain": spec["chain"], "title": spec["title"], "status": "ok",
        "source": str(source_path.name), "sap": sap, "captured_at": captured,
        "source_rows": len(raw), "products": len(products), "files": len(files),
        "skipped": dict(skipped), "file_index": files,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Экспорт grocery → Catalog Desk Export v2")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="папка назначения")
    parser.add_argument("--chains", default="all",
                        help="список сетей через запятую или all (по умолчанию)")
    parser.add_argument("--single-file", action="store_true",
                        help="один JSON на сеть вместо файла на категорию")
    parser.add_argument("--include-no-price", action="store_true",
                        help="включать товары без цены (prices.current = null)")
    parser.add_argument("--limit", type=int, default=None, help="ограничить число записей (для теста)")
    parser.add_argument("--dry-run", action="store_true", help="посчитать, но не писать файлы")
    args = parser.parse_args()

    if args.chains == "all":
        keys = list(CHAIN_SPECS)
    else:
        keys = [x.strip() for x in args.chains.split(",") if x.strip()]
        unknown = [x for x in keys if x not in CHAIN_SPECS]
        if unknown:
            parser.error(f"неизвестные сети: {', '.join(unknown)}; доступно: {', '.join(CHAIN_SPECS)}")

    out_root = args.out
    if not args.dry_run:
        out_root.mkdir(parents=True, exist_ok=True)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "format": "catalog-desk-export-v2",
        "collection_mode": "api-snapshot",
        "chains": [],
    }
    total_products = total_files = 0
    for key in keys:
        spec = CHAIN_SPECS[key]
        if args.dry_run:
            raw = load_items(BASE_DIR / spec["file"]) if (BASE_DIR / spec["file"]).exists() else []
            ok = 0
            for item in raw:
                product, reason, _ = normalize(spec, item, args.include_no_price)
                if product:
                    ok += 1
            result = {"chain": spec["chain"], "title": spec["title"], "status": "dry-run",
                      "source_rows": len(raw), "products": ok}
        else:
            result = write_chain(key, spec, out_root, args.single_file,
                                 args.include_no_price, args.limit)
        manifest["chains"].append(result)
        total_products += int(result.get("products") or 0)
        total_files += int(result.get("files") or 0)
        print(f"[{key}] {result.get('status')}: товаров {result.get('products', 0)}, "
              f"файлов {result.get('files', 0)}, пропусков {result.get('skipped', {})}")

    manifest["totals"] = {"products": total_products, "files": total_files}
    if not args.dry_run:
        (out_root / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\nИТОГ: {total_products} товаров, {total_files} файлов → {out_root}")
        print(f"Манифест: {out_root / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
