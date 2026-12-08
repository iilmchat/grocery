"""Synthetic product-details fixtures for all nine Grocery retailers.

No network, no production data, no database. The builder produces valid
snapshots and writes the static JSON fixtures used by the test suite.
"""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

from validators.identifiers import compute_gtin_check_digit
from validators.product_details import (
    compute_catalog_record_hash,
    new_snapshot_id,
    seal_snapshot,
)

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
VALID_DIR = FIXTURES / "valid"
INVALID_DIR = FIXTURES / "invalid"

COLLECTED_AT = "2026-12-08T10:00:00+00:00"
FETCHED_AT = "2026-12-08T09:59:58+00:00"
COLLECTOR_VERSION = "0.1.0"


def _sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _gtin13(base12: str) -> str:
    """Build a valid GTIN-13 from 12 digits using the shared GS1 helper."""

    if len(base12) != 12 or not base12.isdigit():
        raise ValueError("base12 must have 12 digits")
    return base12 + str(compute_gtin_check_digit(base12))


def _fixture_snapshot_id(*parts: str) -> str:
    """Stable UUIDv4-shaped ID for a synthetic fixture.

    Real collection attempts use :func:`validators.product_details.new_snapshot_id`
    (random UUIDv4).  Static fixtures use a deterministic value so that
    regenerating them does not create diff noise.
    """

    digest = hashlib.sha256("|".join(parts).encode("utf-8")).digest()
    raw = bytearray(digest[:16])
    raw[6] = (raw[6] & 0x0F) | 0x40
    raw[8] = (raw[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(raw)))


GTIN = _gtin13("460123456789")


def locator(kind: str, value: str, raw: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"kind": kind, "locator": value}
    if raw is not None:
        item["raw_value"] = raw
    return item


def evidence_type_for(kind: str) -> str:
    return {
        "json_ld": "structured_data",
        "dom_selector": "dom_text",
        "api_field": "api_field",
        "meta_tag": "meta_tag",
        "page_text": "page_text",
    }.get(kind, "other")


def field_text(
    value: str | None,
    *,
    state: str = "present",
    kind: str = "api_field",
    where: str = "product",
    evidence_refs: list[str] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {"state": state}
    if value is not None:
        item["value"] = value
        item["source_locator"] = locator(kind, where, value)
    if evidence_refs:
        item["evidence_refs"] = evidence_refs
    return item


def evidence(
    eid: str,
    kind: str,
    where: str,
    raw: str,
    *,
    url: str,
    extracted: Any = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "evidence_id": eid,
        "kind": kind,
        "locator": where,
        "source_url": url,
        "fetched_at": FETCHED_AT,
        "raw_value": raw,
        "content_hash": _sha(raw),
    }
    if extracted is not None:
        item["extracted_value"] = extracted
    return item


def price_mapping(
    *,
    scale: str,
    regular: str | None,
    current: str | None,
    promo: str | None,
    old: str | None,
    loyalty: str | None,
    unit: str | None,
    range_fields: list[str] | None = None,
    reconciliation: str = "none",
) -> dict[str, Any]:
    return {
        "source_currency": "RUB",
        "source_amount_scale": scale,
        "regular_field": regular,
        "current_field": current,
        "promo_field": promo,
        "old_field": old,
        "loyalty_field": loyalty,
        "unit_price_field": unit,
        "range_fields": range_fields or [],
        "reconciliation": reconciliation,
    }


RETAILERS: dict[str, dict[str, Any]] = {
    "auchan": {
        "id": 628149,
        "id_type": "integer",
        "name": "Фейхоа, вес",
        "brand": "Ашан",
        "url": "https://www.auchan.ru/product/feyhoa_kg_ves/",
        "catalog_url": "https://www.auchan.ru/catalog/ovoschi-frukty-zelen-griby-yagody/",
        "category": ["Овощи, фрукты, орехи", "Фрукты", "Экзотические"],
        "category_ids": ["ovoschi-frukty-zelen-griby-yagody"],
        "composition": "Фейхоа свежая.",
        "nutrition": [
            {"name": "Белки", "amount": "1.0", "unit": "г"},
            {"name": "Жиры", "amount": "0.7", "unit": "г"},
            {"name": "Углеводы", "amount": "11.0", "unit": "г"},
        ],
        "energy": {"kcal": "49", "kj": "205"},
        "allergens": [],
        "attributes": [
            {"name": "Страна происхождения", "value": "Россия", "unit": None},
            {"name": "Тип", "value": "Свежие фрукты", "unit": None},
        ],
        "packaging": {
            "net_content": {"value": "1", "unit": "kg"},
            "units_per_pack": None,
            "package_type": "weight",
            "weight_text": "1 кг",
        },
        "reviews": {"rating": "4.6", "rating_scale": 5, "count": 12},
        "images": [
            "https://www.auchan.ru/files/original/36330468",
            "https://www.auchan.ru/files/original/36330469",
            "https://www.auchan.ru/files/original/36330470",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "productId": 628149,
            "code": "feyhoa_kg_ves",
            "title": "Фейхоа, вес",
            "price": {"value": 249.99, "per": "weight_kg"},
            "oldPrice": {"value": 449.99},
            "discountPercent": 44,
        },
        "payload": {
            "product_code": "feyhoa_kg_ves",
            "price_per": "weight_kg",
            "discount_percent": 44,
            "rating": "4.6",
            "reviews_count": 12,
            "badges": ["discount"],
            "stock_not_available": False,
            "merchant_id": 0,
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="oldPrice.value",
            current="price.value",
            promo="price.value when discountPercent",
            old="oldPrice.value",
            loyalty=None,
            unit="price.per",
            range_fields=["price_min", "price_max"],
        ),
        "prices": {
            "regular": "449.99",
            "current": "249.99",
            "old": "449.99",
            "promo": "249.99",
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
    },
    "chizhik": {
        "id": 4424136,
        "id_type": "integer",
        "name": "Сыр творожный Чижик классический, 300 г",
        "brand": "Чижик",
        "url": "https://chizhik.club/product/4424136/",
        "catalog_url": "https://chizhik.club/catalog/syry--264C39172/",
        "category": ["Молочные продукты", "Сыры"],
        "category_ids": ["264C39172"],
        "composition": "Молоко нормализованное, соль, закваска.",
        "nutrition": [
            {"name": "Белки", "amount": "5.0", "unit": "г"},
            {"name": "Жиры", "amount": "23.0", "unit": "г"},
            {"name": "Углеводы", "amount": "3.0", "unit": "г"},
        ],
        "energy": {"kcal": "240", "kj": "1004"},
        "allergens": ["молоко"],
        "attributes": [
            {"name": "Жирность", "value": "23", "unit": "%"},
            {"name": "Срок хранения", "value": "30 суток", "unit": None},
        ],
        "packaging": {
            "net_content": {"value": "300", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "300 г",
        },
        "reviews": {"rating": "4.0", "rating_scale": 5, "count": 321},
        "images": [
            "https://catalog-images.x5static.net/product/2048466-main/800x800.jpeg",
            "https://catalog-images.x5static.net/product/2048466-2/800x800.jpeg",
            "https://catalog-images.x5static.net/product/2048466-3/800x800.jpeg",
        ],
        "channel": "delivery",
        "store_id": "HBBN",
        "store_key_type": "store_code",
        "source_record": {
            "plu": 4424136,
            "name": "Сыр творожный Чижик классический, 300 г",
            "prices": {"regular": "149.0", "discount": None},
            "uom": "шт",
            "rating": {"rating_average": 4.0, "rates_count": 321},
        },
        "payload": {
            "plu": 4424136,
            "store_id": "HBBN",
            "price_regular": "149.00",
            "promo_price": None,
            "promo_source_field": None,
            "stock_limit": "5.00",
            "max_qty_per_order": "10.00",
            "orange_loyalty_points": 70,
            "property_clarification": "300 г",
            "uom": "шт",
            "rating_average": "4.0",
            "rates_count": 321,
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="prices.regular",
            current="prices.regular unless promo",
            promo="prices.discount|cpd_promo_price|markdown",
            old=None,
            loyalty=None,
            unit="uom",
            reconciliation="documented",
        ),
        "prices": {
            "regular": "149.00",
            "current": "149.00",
            "old": None,
            "promo": None,
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
    },
    "dixy": {
        "id": "2000538475",
        "id_type": "string",
        "name": "Зефир Dolcemania бело-розовый 300 г",
        "brand": "Dolce Mania",
        "url": "https://dixy.ru/product/zefir-dolchemania-belo-rozovyy-300g-2000538475/",
        "catalog_url": "https://dixy.ru/catalog/skidki-po-karte/",
        "category": ["Сладости", "Зефир"],
        "category_ids": ["skidki-po-karte"],
        "composition": "Сахар, патока, пектин, ароматизатор.",
        "nutrition": [
            {"name": "Белки", "amount": "0.0", "unit": "г"},
            {"name": "Жиры", "amount": "3.0", "unit": "г"},
            {"name": "Углеводы", "amount": "62.0", "unit": "г"},
        ],
        "energy": {"kcal": "280", "kj": "1172"},
        "allergens": [],
        "attributes": [
            {"name": "Вес", "value": "300", "unit": "г"},
        ],
        "packaging": {
            "net_content": {"value": "300", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "300 г",
        },
        "reviews": {"rating": "4.6", "rating_scale": 5, "count": 17},
        "images": [
            "https://dixy.ru/upload/iblock/d8a/et3zcfhuo3itxgjj5b4c32kdtxdtexw3.webp",
            "https://dixy.ru/upload/iblock/d8a/et3zcfhuo3itxgjj5b4c32kdtxdtexw4.webp",
            "https://dixy.ru/upload/iblock/d8a/et3zcfhuo3itxgjj5b4c32kdtxdtexw5.webp",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "product_id": "2000538475",
            "sku": "2000538475",
            "name": "Зефир Dolcemania бело-розовый 300 г",
            "price": 139.9,
            "price_currency": "RUB",
        },
        "payload": {
            "product_key": "/product/zefir-dolchemania-belo-rozovyy-300g-2000538475/",
            "category_name": "Зефир",
            "breadcrumbs_raw": ["Главная", "Каталог", "Сладости"],
            "stores_count": 2483,
            "sku": "2000538475",
            "price_currency": "RUB",
            "price_range_as_collected": {
                "min": "139.90",
                "max": "139.90",
                "role": "unreconciled",
            },
            "price_old": None,
            "rating_raw": "4.6",
            "badge": None,
            "detail_source": "json_ld",
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="price_old or price_max (unreconciled)",
            current="json_ld offers.price for detail snapshots",
            promo="price_min when price_old present (unreconciled)",
            old="price_old",
            loyalty=None,
            unit=None,
            range_fields=["price_min", "price_max"],
            reconciliation="unreconciled",
        ),
        "prices": {
            "regular": None,
            "current": "139.90",
            "old": None,
            "promo": None,
        },
        "access_mode": "json_ld",
        "locator_kind": "json_ld",
        "additional_id": {"kind": "sku", "value": "2000538475"},
    },
    "globus": {
        "id": "000000000000746791_ST",
        "id_type": "string",
        "name": "Каша ржаная Yelli яблоко-корица 60 г",
        "brand": "Yelli",
        "url": "https://online.globus.ru/products/kasha-rzhanaya-yelli-yabloko-koricza-60g-746791_ST/",
        "catalog_url": "https://online.globus.ru/catalog/",
        "category": ["Акции", "Бакалея", "Здоровый выбор"],
        "category_ids": [20],
        "composition": "Рожь, яблоко, корица.",
        "nutrition": [
            {"name": "Белки", "amount": "8.0", "unit": "г"},
            {"name": "Жиры", "amount": "2.0", "unit": "г"},
            {"name": "Углеводы", "amount": "61.0", "unit": "г"},
        ],
        "energy": {"kcal": "310", "kj": "1297"},
        "allergens": ["глютен"],
        "attributes": [
            {"name": "Вес", "value": "60", "unit": "г"},
        ],
        "packaging": {
            "net_content": {"value": "60", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "60 г",
        },
        "reviews": {"rating": "4.4", "rating_scale": 5, "count": 8},
        "images": [
            "https://image.globus.ru/mobile/57/97/4875797.jpg",
            "https://image.globus.ru/mobile/57/97/4875798.jpg",
            "https://image.globus.ru/mobile/57/97/4875799.jpg",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "id": "000000000000746791_ST",
            "name_optional": "Каша ржаная Yelli",
            "name_required": "яблоко-корица 60г",
            "price": 7399,
            "cost": 9999,
            "price_representation": {"style": "special"},
        },
        "payload": {
            "category_id": 20,
            "unit_price_text": "1 шт",
            "package_type": "piece",
            "weight_text": "60 г",
            "basket_step": "1",
            "quantity_max": 10,
            "price_style": "special",
            "order_price": "73.99",
            "badges": ["special"],
        },
        "mapping": price_mapping(
            scale="kopecks",
            regular="cost",
            current="price",
            promo="price when price_representation.style starts with special",
            old="cost",
            loyalty=None,
            unit="unit_price_text",
        ),
        "prices": {
            "regular": "99.99",
            "current": "73.99",
            "old": "99.99",
            "promo": "73.99",
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
        "additional_id": {"kind": "sku", "value": "746791"},
    },
    "magnit": {
        "id": "1000362586",
        "id_type": "string",
        "name": "Икра лососевая столовая имитация 230 г",
        "brand": "Русское море",
        "url": "https://magnit.ru/product/1000362586-russkoe_more_ikra_lososevaya",
        "catalog_url": "https://magnit.ru/catalog/5001/",
        "category": ["Продукты", "Рыба и морепродукты", "Икра"],
        "category_ids": ["5001"],
        "composition": "Икра лососевая имитация, соль, масло.",
        "nutrition": [
            {"name": "Белки", "amount": "6.0", "unit": "г"},
            {"name": "Жиры", "amount": "12.0", "unit": "г"},
            {"name": "Углеводы", "amount": "4.0", "unit": "г"},
        ],
        "energy": {"kcal": "148", "kj": "619"},
        "allergens": ["рыба"],
        "attributes": [
            {"name": "Вес", "value": "230", "unit": "г"},
        ],
        "packaging": {
            "net_content": {"value": "230", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "230 г",
        },
        "reviews": {"rating": "4.8", "rating_scale": 5, "count": 45},
        "images": [
            "https://images-foodtech.magnit.ru/Vjlv5zAsIolq6ydiKqIcULzPYlf3ZS1bA88_FNKJ-G4/rs:fit:416:416/plain/s3://img-dostavka/catalog/uf/05b/05b73f8f0a17c479430f0aa9a12aab3e/445fda691f47f81b8b7b32bfed7c0df9.jpeg@webp",
            "https://images-foodtech.magnit.ru/Vjlv5zAsIolq6ydiKqIcULzPYlf3ZS1bA88_FNKJ-G5/rs:fit:416:416/plain/s3://img-dostavka/catalog/uf/05b/05b73f8f0a17c479430f0aa9a12aab3e/445fda691f47f81b8b7b32bfed7c0df8.jpeg@webp",
            "https://images-foodtech.magnit.ru/Vjlv5zAsIolq6ydiKqIcULzPYlf3ZS1bA88_FNKJ-G6/rs:fit:416:416/plain/s3://img-dostavka/catalog/uf/05b/05b73f8f0a17c479430f0aa9a12aab3e/445fda691f47f81b8b7b32bfed7c0df7.jpeg@webp",
        ],
        "channel": "online",
        "store_id": "992301",
        "store_key_type": "store_code",
        "source_record": {
            "productId": 1000362586,
            "name": "Икра лососевая столовая имитация 230 г",
            "price": 7900,
            "promotion": {"oldPrice": 8999},
            "quantity": 11,
            "seoCode": "russkoe_more_ikra_lososevaya",
        },
        "payload": {
            "category_id": "5001",
            "store_code": "992301",
            "stock_limit": 11,
            "rating": "4.8",
            "promo_old_price": "89.99",
            "seo_code": "russkoe_more_ikra_lososevaya",
            "gallery_urls": [
                "https://images-foodtech.magnit.ru/Vjlv5zAsIolq6ydiKqIcULzPYlf3ZS1bA88_FNKJ-G4/rs:fit:416:416/plain/s3://img-dostavka/catalog/uf/05b/05b73f8f0a17c479430f0aa9a12aab3e/445fda691f47f81b8b7b32bfed7c0df9.jpeg@webp"
            ],
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="promotion.oldPrice or price",
            current="price",
            promo="price when promotion.oldPrice",
            old="promotion.oldPrice",
            loyalty=None,
            unit=None,
            reconciliation="documented",
        ),
        "prices": {
            "regular": "89.99",
            "current": "79.00",
            "old": "89.99",
            "promo": "79.00",
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
        "additional_id": {"kind": "internal_id", "value": "1000362586"},
    },
    "perekrestok": {
        "id": "4250086",
        "id_type": "string",
        "name": "Фильтр-кувшин Барьер Эверест 1.7 л",
        "brand": "Барьер",
        "url": "https://www.perekrestok.ru/product/filtr-kuvshin-barer-everest-1-7l--4250086",
        "catalog_url": "https://www.perekrestok.ru/catalog/discounts",
        "category": ["Товары для дома", "Фильтры для воды"],
        "category_ids": ["discounts"],
        "composition": None,
        "nutrition": None,
        "allergens": None,
        "attributes": [
            {"name": "Объём", "value": "1.7", "unit": "л"},
        ],
        "packaging": {
            "net_content": {"value": "1.7", "unit": "l"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "1.7 л",
        },
        "reviews": {"rating": None, "rating_scale": 5, "count": None},
        "images": [
            "https://catalog-images.x5static.net/product/1470390-main/320x320.jpeg",
            "https://catalog-images.x5static.net/product/1470390-2/320x320.jpeg",
            "https://catalog-images.x5static.net/product/1470390-3/320x320.jpeg",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "product_id": "4250086",
            "name": "Фильтр-кувшин Барьер Эверест 1.7 л",
            "price_min": 999.99,
            "price_max": 1399.0,
            "badge": "-29%",
        },
        "payload": {
            "category_slug": "discounts",
            "badge": "-29%",
            "price_range_as_collected": {
                "min": "999.99",
                "max": "1399.00",
                "role": "unreconciled",
            },
            "dom_price_candidates": ["999.99", "1399.00"],
            "x5_family": True,
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="price_max (unreconciled)",
            current="price_min (unreconciled, not asserted as current)",
            promo="price_min when price_max > price_min (unreconciled)",
            old="price_max (unreconciled)",
            loyalty=None,
            unit=None,
            range_fields=["price_min", "price_max"],
            reconciliation="unreconciled",
        ),
        "prices": {
            "regular": None,
            "current": None,
            "old": None,
            "promo": None,
        },
        "access_mode": "browser_dom",
        "locator_kind": "dom_selector",
        "non_food": True,
    },
    "pyaterochka": {
        "id": "4201519",
        "id_type": "string",
        "name": "Сырники жареные Перекрёсток Select 440 г",
        "brand": "Перекрёсток Select",
        "url": "https://5ka.ru/product/syrniki-zharenye-perekryostok-select-440g--4201519/",
        "catalog_url": "https://5ka.ru/catalog/gotovaya-eda--251C12884/",
        "category": ["Готовая еда", "Сырники"],
        "category_ids": ["gotovaya-eda"],
        "composition": "Творог, мука, сахар, яйцо.",
        "nutrition": [
            {"name": "Белки", "amount": "12.0", "unit": "г"},
            {"name": "Жиры", "amount": "9.0", "unit": "г"},
            {"name": "Углеводы", "amount": "25.0", "unit": "г"},
        ],
        "energy": {"kcal": "230", "kj": "962"},
        "allergens": ["молоко", "глютен", "яйцо"],
        "attributes": [
            {"name": "Вес", "value": "440", "unit": "г"},
        ],
        "packaging": {
            "net_content": {"value": "440", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "440 г",
        },
        "reviews": {"rating": "4.7", "rating_scale": 5, "count": 31},
        "images": [
            "https://catalog-images.x5static.net/product/1513467-main/320x320.jpeg",
            "https://catalog-images.x5static.net/product/1513467-2/320x320.jpeg",
            "https://catalog-images.x5static.net/product/1513467-3/320x320.jpeg",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "product_id": "4201519",
            "name": "Сырники жареные Перекрёсток Select 440 г",
            "price_min": 479.99,
            "price_max": 479.99,
            "badge": "Скидка дня",
        },
        "payload": {
            "category_slug": "gotovaya-eda",
            "plu": "4201519",
            "sap_code": "35XY",
            "badge": "Скидка дня",
            "price_range_as_collected": {
                "min": "479.99",
                "max": "479.99",
                "role": "unreconciled",
            },
            "dom_price_candidates": ["479.99"],
            "x5_family": True,
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="price_max (unreconciled)",
            current="price_min (unreconciled, not asserted as current)",
            promo="price_min when price_max > price_min (unreconciled)",
            old="price_max (unreconciled)",
            loyalty=None,
            unit=None,
            range_fields=["price_min", "price_max"],
            reconciliation="unreconciled",
        ),
        "prices": {
            "regular": None,
            "current": None,
            "old": None,
            "promo": None,
        },
        "access_mode": "browser_dom",
        "locator_kind": "dom_selector",
    },
    "tvoydom": {
        "id": "1000633",
        "id_type": "string",
        "name": "Чайник электрический Bork Home HS830 GG",
        "brand": "Bork",
        "url": "https://tvoydom.ru/catalog/1002884063/",
        "catalog_url": "https://tvoydom.ru/catalog/",
        "category": ["Бытовая техника", "Техника для кухни", "Чайники"],
        "category_ids": [7247],
        "composition": None,
        "nutrition": None,
        "allergens": None,
        "materials": "Нержавеющая сталь, стекло, пластик.",
        "attributes": [
            {"name": "Мощность", "value": "2200", "unit": "Вт"},
            {"name": "Объём", "value": "1.7", "unit": "л"},
        ],
        "packaging": {
            "net_content": {"value": "1.7", "unit": "l"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "1.7 л",
        },
        "reviews": {"rating": "4.5", "rating_scale": 5, "count": 12},
        "images": [
            "https://tvoydom.ru/photos/100/288/1002884063/1002884063_01.jpg",
            "https://tvoydom.ru/photos/100/288/1002884063/1002884063_02.jpg",
            "https://tvoydom.ru/photos/100/288/1002884063/1002884063_03.jpg",
        ],
        "channel": "online",
        "store_id": None,
        "store_key_type": None,
        "source_record": {
            "id": 1000633,
            "code": "1002884063",
            "name": "Чайник электрический Bork Home HS830 GG",
            "price": 45000,
            "discountPrice": None,
            "barcodes": [GTIN],
            "canBuy": True,
            "availableShops": 3,
        },
        "payload": {
            "code": "1002884063",
            "section_id": 7247,
            "barcodes": [GTIN],
            "measure": "шт",
            "discount": 0,
            "regular_price": "45000.00",
            "promo_price": None,
            "available_shops": 3,
            "stock_limit": 0,
            "rating": {"value": "4.5", "max": 5, "count": 12},
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="price",
            current="discountPrice if lower else price",
            promo="discountPrice",
            old="price",
            loyalty=None,
            unit="measure",
            reconciliation="documented",
        ),
        "prices": {
            "regular": "45000.00",
            "current": "45000.00",
            "old": None,
            "promo": None,
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
        "gtin": GTIN,
        "non_food": True,
    },
    "verny": {
        "id": "8d805839-9cba-452e-8712-e5379c2b7e75",
        "id_type": "string",
        "name": "Сосиски молочные Верный 360 г",
        "brand": "Верный",
        "url": "https://verno-dostavka.ru/product/8d805839-9cba-452e-8712-e5379c2b7e75",
        "catalog_url": "https://verno-dostavka.ru/",
        "category": ["Колбасные изделия", "Сосиски"],
        "category_ids": ["f298fbb5-552a-11e9-90e8-0050569e6dcc"],
        "composition": "Мясо птицы, соль, специи.",
        "nutrition": [
            {"name": "Белки", "amount": "12.0", "unit": "г"},
            {"name": "Жиры", "amount": "22.0", "unit": "г"},
            {"name": "Углеводы", "amount": "3.0", "unit": "г"},
        ],
        "energy": {"kcal": "260", "kj": "1088"},
        "allergens": [],
        "attributes": [
            {"name": "Вес", "value": "360", "unit": "г"},
        ],
        "packaging": {
            "net_content": {"value": "360", "unit": "g"},
            "units_per_pack": 1,
            "package_type": "piece",
            "weight_text": "360 г",
        },
        "reviews": {"rating": "4.2", "rating_scale": 5, "count": 9},
        "images": [
            "https://app.verno-dostavka.ru/imagedb/prods/131207_0_1.jpg",
            "https://app.verno-dostavka.ru/imagedb/prods/131207_0_2.jpg",
            "https://app.verno-dostavka.ru/imagedb/prods/131207_0_3.jpg",
        ],
        "channel": "delivery",
        "store_id": "3fae6d6e-0b8a-4b9e-9f18-7d9f2b8e1a10",
        "store_key_type": "uuid",
        "source_record": {
            "id": "8d805839-9cba-452e-8712-e5379c2b7e75",
            "item_code": "131207",
            "display_name": "Сосиски молочные Верный 360 г",
            "unit": "г",
        },
        "payload": {
            "item_code": "131207",
            "category_uuid": "f298fbb5-552a-11e9-90e8-0050569e6dcc",
            "unit": "кг",
            "source_unit": "г",
            "price_for_unit": "0.19",
            "store_id": "3fae6d6e-0b8a-4b9e-9f18-7d9f2b8e1a10",
            "weight_price_normalized": True,
            "normalization": {
                "from_unit": "г",
                "to_unit": "кг",
                "factor": "1000",
                "basis": "API price is RUB per gram; snapshot converts to RUB per kg",
            },
        },
        "mapping": price_mapping(
            scale="rubles",
            regular="price_for_unit",
            current="with_sale",
            promo="with_sale when < price_for_unit",
            old="price_for_unit",
            loyalty=None,
            unit="unit",
            reconciliation="documented",
        ),
        "prices": {
            "regular": "189.99",
            "current": "189.99",
            "old": None,
            "promo": None,
        },
        "access_mode": "http_api",
        "locator_kind": "api_field",
        "additional_id": {"kind": "manufacturer_code", "value": "131207"},
    },
}


def _evidence_for(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    kind = cfg["locator_kind"]
    url = cfg["url"]
    raw = cfg["name"]
    items = [
        evidence("ev_identity", kind, "identity.external_product_id", str(cfg["id"]), url=url),
        evidence("ev_name", kind, "product.name", raw, url=url),
        evidence("ev_category", kind, "category", " > ".join(cfg["category"]), url=url),
        evidence("ev_price_regular", kind, "price.regular", cfg["prices"]["regular"] or "", url=url),
        evidence("ev_availability", kind, "availability", "available", url=url),
        evidence("ev_image_primary", "dom_selector", "img.primary", cfg["images"][0], url=url),
        evidence("ev_image_gallery_2", "dom_selector", "img.gallery[1]", cfg["images"][1], url=url),
        evidence("ev_image_gallery_3", "dom_selector", "img.gallery[2]", cfg["images"][2], url=url),
    ]
    if cfg.get("brand"):
        items.append(evidence("ev_brand", kind, "product.brand", cfg["brand"], url=url))
    if cfg.get("composition"):
        items.append(evidence("ev_composition", kind, "product.composition", cfg["composition"], url=url))
    if cfg.get("nutrition"):
        items.append(evidence("ev_nutrition", kind, "product.nutrition", "nutrition table", url=url))
    if cfg.get("attributes"):
        items.append(evidence("ev_attributes", kind, "product.attributes", "attributes table", url=url))
    if cfg.get("materials"):
        items.append(evidence("ev_materials", kind, "product.materials", cfg["materials"], url=url))
    if cfg["prices"].get("current"):
        items.append(evidence("ev_price_current", kind, "price.current", cfg["prices"]["current"], url=url))
    if cfg["prices"].get("old"):
        items.append(evidence("ev_price_old", kind, "price.old", cfg["prices"]["old"], url=url))
    if cfg["prices"].get("promo"):
        items.append(evidence("ev_price_promo", kind, "price.promo", cfg["prices"]["promo"], url=url))
    items.append(evidence("ev_condition", "page_text", "promo.condition", "Цена по карте лояльности", url=url))
    items.append(evidence("ev_reviews", kind, "reviews", "rating block", url=url))
    items.append(evidence("ev_packaging", kind, "packaging", cfg["packaging"].get("weight_text") or "", url=url))
    return items


def _product(cfg: dict[str, Any]) -> dict[str, Any]:
    non_food = bool(cfg.get("non_food"))
    has_nutrition = bool(cfg.get("nutrition")) and not non_food
    has_allergens = bool(cfg.get("allergens")) and not non_food
    product: dict[str, Any] = {
        "name": cfg["name"],
        "name_source_locator": locator(cfg["locator_kind"], "product.name", cfg["name"]),
        "name_evidence_refs": ["ev_name"],
        "brand": field_text(
            cfg.get("brand"),
            evidence_refs=["ev_brand"] if cfg.get("brand") else None,
        ),
        "description": field_text(
            f"{cfg['name']} — подробная карточка товара.",
            evidence_refs=["ev_name"],
        ),
        "category": {
            "state": "present",
            "path": list(cfg["category"]),
            "leaf": cfg["category"][-1],
            "retailer_category_ids": list(cfg["category_ids"]),
            "source_locator": locator(cfg["locator_kind"], "category", " > ".join(cfg["category"])),
            "evidence_refs": ["ev_category"],
        },
        "composition": field_text(
            cfg.get("composition") if not non_food else None,
            state="present" if cfg.get("composition") and not non_food else "not_applicable",
            evidence_refs=["ev_composition"] if cfg.get("composition") and not non_food else None,
        ),
        "nutrition": {
            "state": "present" if has_nutrition else "not_applicable",
            "basis": "per_100g" if has_nutrition else None,
            "source_locator": locator(cfg["locator_kind"], "nutrition"),
        },
        "allergens": {
            "state": "present" if has_allergens else "not_applicable",
            "source_locator": locator(cfg["locator_kind"], "allergens"),
        },
        "attributes": {
            "state": "present",
            "items": cfg["attributes"],
            "source_locator": locator(cfg["locator_kind"], "attributes"),
            "evidence_refs": ["ev_attributes"],
        },
        "packaging": {
            "state": "present",
            "net_content": cfg["packaging"]["net_content"],
            "units_per_pack": cfg["packaging"]["units_per_pack"],
            "package_type": cfg["packaging"]["package_type"],
            "weight_text": cfg["packaging"]["weight_text"],
            "source_locator": locator(cfg["locator_kind"], "packaging"),
            "evidence_refs": ["ev_packaging"],
        },
        "reviews": {
            "state": "present",
            "rating_scale": cfg["reviews"]["rating_scale"],
            "aspects": [],
            "source_locator": locator(cfg["locator_kind"], "reviews"),
            "evidence_refs": ["ev_reviews"],
        },
    }
    if has_nutrition:
        product["nutrition"]["items"] = cfg["nutrition"]
        product["nutrition"]["energy"] = cfg.get("energy")
        product["nutrition"]["evidence_refs"] = ["ev_nutrition"]
    if has_allergens:
        product["allergens"]["items"] = cfg["allergens"]
    if cfg["reviews"].get("rating") is not None:
        product["reviews"]["rating"] = cfg["reviews"]["rating"]
    if cfg["reviews"].get("count") is not None:
        product["reviews"]["count"] = cfg["reviews"]["count"]
    if cfg["reviews"].get("rating") is None and cfg["reviews"].get("count") is None:
        product["reviews"]["state"] = "unknown"
        product["reviews"].pop("rating_scale", None)
    if non_food and cfg.get("materials"):
        product["materials"] = field_text(
            cfg["materials"], evidence_refs=["ev_materials"]
        )
    return product


def _prices(cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    p = cfg["prices"]
    obs: list[dict[str, Any]] = []
    conditions: list[dict[str, Any]] = []

    def add(
        oid: str,
        role: str,
        value: str | None,
        *,
        ref: str | None = None,
        association: str = "not_applicable",
        unit: dict[str, Any] | None = None,
        bundle: dict[str, Any] | None = None,
        label: str = "Цена",
        evidence_id: str | None = None,
    ) -> None:
        if value is None:
            return
        item: dict[str, Any] = {
            "observation_id": oid,
            "price_role": role,
            "value": value,
            "currency": "RUB",
            "source_label": label,
            "source_context": {
                "page": "product_detail",
                "component": "main_price",
                "source_field": role,
                "raw_text": f"{value} ₽",
            },
            "evidence_type": evidence_type_for(cfg["locator_kind"]),
            "collected_at": COLLECTED_AT,
            "association_status": association,
            "source_locator": locator(cfg["locator_kind"], f"price.{role}", value),
        }
        if ref is not None:
            item["condition_ref"] = ref
        if unit is not None:
            item["unit"] = unit
        if bundle is not None:
            item["bundle_quantity"] = bundle
        if evidence_id:
            item["evidence_refs"] = [evidence_id]
        obs.append(item)

    add("po_regular", "regular", p.get("regular"), label="Обычная цена", evidence_id="ev_price_regular")
    add("po_current", "current", p.get("current"), label="Текущая цена", evidence_id="ev_price_current")
    add("po_old", "old_price", p.get("old"), label="Старая цена", evidence_id="ev_price_old")

    has_promo = bool(p.get("promo"))
    if has_promo:
        conditions.append(
            {
                "condition_id": "cond_loyalty",
                "condition_type": "loyalty_card",
                "text": "Цена по карте лояльности",
                "normalized": {
                    "loyalty_program": "Клуб друзей",
                    "discount_percent": "10",
                },
                "association_status": "linked",
                "linked_observation_ids": ["po_promo"],
                "evidence_type": "page_text",
                "collected_at": COLLECTED_AT,
                "source_locator": locator("page_text", "promo block", "Цена по карте"),
                "evidence_refs": ["ev_condition"],
            }
        )
        add(
            "po_promo",
            "promo",
            p.get("promo"),
            ref="cond_loyalty",
            association="linked",
            label="Цена по акции",
            evidence_id="ev_price_promo",
        )
    return obs, conditions


def build_snapshot(
    retailer_key: str,
    variant: str = "full",
    *,
    overrides: dict[str, Any] | None = None,
    snapshot_id: str | None = None,
) -> dict[str, Any]:
    if retailer_key not in RETAILERS:
        raise KeyError(f"unknown synthetic retailer {retailer_key!r}")
    cfg = copy.deepcopy(RETAILERS[retailer_key])
    product = _product(cfg)
    prices, conditions = _prices(cfg)

    identity: dict[str, Any] = {
        "retailer_key": retailer_key,
        "external_product_id": cfg["id"],
        "id_value_type": cfg["id_type"],
        "additional_ids": [],
        "gtin": None,
        "source_url": cfg["url"],
        "identity_status": "verified",
        "identity_evidence": [
            {
                "evidence_type": evidence_type_for(cfg["locator_kind"]),
                "locator": locator(cfg["locator_kind"], "identity.external_product_id", str(cfg["id"])),
                "observed_value": cfg["id"],
                "note": "ID taken directly from the source field",
            }
        ],
    }
    extra_id = cfg.get("additional_id")
    if extra_id:
        identity["additional_ids"].append(
            {
                "kind": extra_id["kind"],
                "value": extra_id["value"],
                "value_type": "string",
                "source_locator": locator(cfg["locator_kind"], extra_id["kind"], extra_id["value"]),
            }
        )
    if cfg.get("gtin"):
        identity["gtin"] = {
            "value": cfg["gtin"],
            "format": "GTIN-13",
            "source_locator": locator(cfg["locator_kind"], "barcodes[0]", cfg["gtin"]),
        }
        identity["additional_ids"].append(
            {
                "kind": "gtin",
                "value": cfg["gtin"],
                "value_type": "string",
                "source_locator": locator(cfg["locator_kind"], "barcodes[0]", cfg["gtin"]),
            }
        )

    images = []
    for index, url in enumerate(cfg["images"], 1):
        role = "primary" if index == 1 else "gallery"
        images.append(
            {
                "asset_id": f"img_{index}",
                "url": url,
                "role": role,
                "position": index,
                "caption": cfg["name"] if index == 1 else f"{cfg['name']} — вид {index}",
                "alt": cfg["name"],
                "source_locator": locator("dom_selector" if cfg["locator_kind"] == "dom_selector" else cfg["locator_kind"], f"img[{index}]", url),
                "evidence_refs": [
                    "ev_image_primary" if index == 1 else f"ev_image_gallery_{index}"
                ],
            }
        )

    source_record = cfg["source_record"]
    source = {
        "source_url": cfg["url"],
        "fetched_at": FETCHED_AT,
        "retailer_key": retailer_key,
        "catalog_reference": {
            "catalog_id": str(cfg["category_ids"][0]) if cfg["category_ids"] else None,
            "catalog_url": cfg["catalog_url"],
            "category_path": list(cfg["category"]),
            "record_hash": compute_catalog_record_hash(source_record),
            "record_locator": locator("catalog_record", "source row", json.dumps(source_record, ensure_ascii=False)),
        },
        "record_locator": locator(cfg["locator_kind"], "source record", str(cfg["id"])),
        "collector_version": COLLECTOR_VERSION,
        "access_mode": cfg["access_mode"],
        "raw_evidence_refs": [],
    }

    payload = {
        "retailer_key": retailer_key,
        "source_price_mapping": cfg["mapping"],
        "source_record": source_record,
    }
    payload.update(cfg["payload"])

    snapshot: dict[str, Any] = {
        "contract": "grocery.product-details",
        "schema_version": "1.0.0",
        "collector_version": COLLECTOR_VERSION,
        "retailer_key": retailer_key,
        "snapshot_id": snapshot_id or new_snapshot_id(),
        "collected_at": COLLECTED_AT,
        "identity": identity,
        "store_context": {
            "channel": cfg["channel"],
            "store_id": cfg["store_id"],
            "store_key_type": cfg["store_key_type"],
            "store_name": "Синтетический магазин",
            "region": {
                "code": "RU-KDA",
                "name": "Краснодарский край",
                "city": "Краснодар",
            },
            "price_zone": "synthetic",
            "currency_context": "RUB",
            "source_locator": locator(cfg["locator_kind"], "store context"),
            "evidence_refs": ["ev_availability"],
        },
        "source": source,
        "product": product,
        "price_observations": prices,
        "condition_evidence": conditions,
        "availability": {
            "status": "available",
            "source_status_text": "В наличии",
            "orderable": True,
            "quantity": "5",
            "quantity_unit": "pcs",
            "store_scope": "store" if cfg["store_id"] else "chain",
            "source_locator": locator(cfg["locator_kind"], "availability", "available"),
            "evidence_refs": ["ev_availability"],
        },
        "assets": {
            "state": "present",
            "primary_asset_id": "img_1",
            "images": images,
            "documents": [],
            "source_locator": locator("dom_selector", "gallery", "images"),
            "evidence_refs": ["ev_image_primary"],
        },
        "retailer_payload": payload,
        "collection_status": "success",
        "diagnostics": [],
        "evidence": _evidence_for(cfg),
        "raw_evidence": [],
        "integrity": {},
    }

    if "price_range_as_collected" in payload:
        snapshot["diagnostics"].append(
            {
                "code": "PRICE_RANGE_UNRECONCILED",
                "severity": "info",
                "message": (
                    "price_min/price_max are preserved as a source range and "
                    "are not asserted as current/regular prices."
                ),
                "field": "$.retailer_payload.price_range_as_collected",
                "source_locator": locator(cfg["locator_kind"], "price range"),
                "evidence_refs": [],
            }
        )

    # A small raw evidence sample; hash and byte length are verified by tests.
    raw_content = json.dumps(
        {"synthetic": True, "retailer": retailer_key, "id": cfg["id"]},
        ensure_ascii=False,
        sort_keys=True,
    )
    snapshot["raw_evidence"] = [
        {
            "evidence_id": "raw_1",
            "content_type": "application/json",
            "content": raw_content,
            "sha256": _sha(raw_content),
            "byte_length": len(raw_content.encode("utf-8")),
            "truncated": False,
            "source_locator": locator(cfg["locator_kind"], "raw response excerpt"),
            "note": "Synthetic raw evidence excerpt; no cookies or headers.",
        }
    ]
    snapshot["source"]["raw_evidence_refs"] = ["raw_1"]

    if overrides:
        for path, value in overrides.items():
            _set_path(snapshot, path, value)
    _apply_variant(snapshot, variant, cfg)
    # Variants may remove or rewrite the source record; keep its hash honest.
    catalog_reference = snapshot.get("source", {}).get("catalog_reference")
    if isinstance(catalog_reference, dict):
        catalog_reference["record_hash"] = compute_catalog_record_hash(
            snapshot["retailer_payload"]["source_record"]
        )
    return seal_snapshot(snapshot)


def _set_path(target: dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    node: Any = target
    for part in parts[:-1]:
        if isinstance(node, list):
            node = node[int(part)]
        else:
            node = node.setdefault(part, {})
    last = parts[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


def _remove_path(target: dict[str, Any], dotted: str) -> None:
    parts = dotted.split(".")
    node: Any = target
    for part in parts[:-1]:
        if isinstance(node, list):
            node = node[int(part)]
        else:
            node = node[part]
    last = parts[-1]
    if isinstance(node, list):
        node.pop(int(last))
    else:
        node.pop(last, None)


def _apply_variant(
    snapshot: dict[str, Any], variant: str, cfg: dict[str, Any]
) -> None:
    if variant == "full":
        return

    if variant == "partial":
        product = snapshot["product"]
        product["brand"] = {"state": "missing_in_source"}
        product["description"] = {"state": "not_extracted"}
        product["composition"] = {"state": "missing_in_source"}
        product["reviews"] = {
            "state": "unknown",
            "rating_scale": 5,
            "aspects": [],
            "source_locator": locator(cfg["locator_kind"], "reviews"),
        }
        snapshot["assets"]["images"] = snapshot["assets"]["images"][:1]
        snapshot["assets"]["evidence_refs"] = ["ev_image_primary"]
        snapshot["price_observations"] = [
            item
            for item in snapshot["price_observations"]
            if item["price_role"] in ("regular", "current", "old_price")
        ]
        snapshot["condition_evidence"] = []
        snapshot["collection_status"] = "partial"
        snapshot["diagnostics"] = [
            {
                "code": "PARTIAL_EXTRACTION",
                "severity": "warning",
                "message": "Composition and reviews were not extracted from the source.",
                "field": "$.product.composition",
                "source_locator": locator(cfg["locator_kind"], "product block"),
                "evidence_refs": [],
            }
        ]
        return

    if variant == "no_image":
        snapshot["assets"] = {
            "state": "missing_in_source",
            "images": [],
            "documents": [],
            "source_locator": locator(cfg["locator_kind"], "gallery"),
        }
        return

    if variant == "no_composition":
        snapshot["product"]["composition"] = {"state": "missing_in_source"}
        return

    if variant == "no_current_price":
        snapshot["price_observations"] = [
            item
            for item in snapshot["price_observations"]
            if item["price_role"] != "current"
        ]
        return

    if variant == "gallery":
        base_url = cfg["images"][0]
        separator = "&" if "?" in base_url else "?"
        extra = {
            "asset_id": "img_4",
            "url": f"{base_url}{separator}variant=4",
            "role": "gallery",
            "position": 4,
            "caption": f"{cfg['name']} — упаковка",
            "alt": cfg["name"],
            "source_locator": locator(cfg["locator_kind"], "img[4]"),
        }
        snapshot["assets"]["images"].append(extra)
        return

    if variant in ("multiple_prices", "promo_conditions"):
        conditions = snapshot["condition_evidence"]
        loyalty_condition = next(
            (c for c in conditions if c.get("condition_id") == "cond_loyalty"),
            None,
        )
        if loyalty_condition is None:
            loyalty_condition = {
                "condition_id": "cond_loyalty",
                "condition_type": "loyalty_card",
                "text": "Цена по карте лояльности",
                "normalized": {
                    "loyalty_program": "Клуб друзей",
                    "discount_percent": "10",
                },
                "association_status": "linked",
                "linked_observation_ids": [],
                "evidence_type": "page_text",
                "collected_at": COLLECTED_AT,
                "source_locator": locator("page_text", "promo block", "Цена по карте"),
                "evidence_refs": ["ev_condition"],
            }
            conditions.append(loyalty_condition)
        if "po_loyalty" not in (loyalty_condition.get("linked_observation_ids") or []):
            loyalty_condition.setdefault("linked_observation_ids", []).append(
                "po_loyalty"
            )

        if variant == "multiple_prices":
            # Keep the scenario independent of which explicit price roles the
            # real collector can prove for this retailer.
            existing_ids = {
                item["observation_id"]
                for item in snapshot["price_observations"]
            }
            for oid, role, value, label in (
                ("po_regular", "regular", "199.90", "Обычная цена"),
                ("po_current", "current", "179.90", "Текущая цена"),
            ):
                if oid in existing_ids:
                    continue
                snapshot["price_observations"].append(
                    {
                        "observation_id": oid,
                        "price_role": role,
                        "value": value,
                        "currency": "RUB",
                        "source_label": label,
                        "source_context": {
                            "page": "product_detail",
                            "component": "synthetic_fixture",
                            "source_field": role,
                            "raw_text": f"{value} ₽",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "association_status": "not_applicable",
                        "source_locator": locator("page_text", f"price.{role}"),
                    }
                )
            snapshot["price_observations"].extend(
                [
                    {
                        "observation_id": "po_loyalty",
                        "price_role": "loyalty",
                        "value": "129.90",
                        "currency": "RUB",
                        "source_label": "Цена по карте",
                        "source_context": {
                            "page": "product_detail",
                            "component": "loyalty_price",
                            "source_field": "loyalty",
                            "raw_text": "129,90 ₽ по карте",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "condition_ref": "cond_loyalty",
                        "association_status": "linked",
                        "source_locator": locator("page_text", "loyalty price"),
                        "evidence_refs": ["ev_condition"],
                    },
                    {
                        "observation_id": "po_unit",
                        "price_role": "unit_price",
                        "value": "329.98",
                        "currency": "RUB",
                        "source_label": "Цена за кг",
                        "source_context": {
                            "page": "product_detail",
                            "component": "unit_price",
                            "source_field": "unit_price",
                            "raw_text": "329,98 ₽/кг",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "association_status": "not_applicable",
                        "unit": {"price_per": "kg", "label": "за килограмм"},
                        "source_locator": locator("page_text", "unit price"),
                    },
                    {
                        "observation_id": "po_bundle",
                        "price_role": "bundle",
                        "value": "239.90",
                        "currency": "RUB",
                        "source_label": "Цена за 2 шт.",
                        "source_context": {
                            "page": "product_detail",
                            "component": "bundle_price",
                            "source_field": "bundle",
                            "raw_text": "2 шт. — 239,90 ₽",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "condition_ref": "cond_quantity",
                        "association_status": "linked",
                        "bundle_quantity": {"value": "2", "unit": "pcs"},
                        "source_locator": locator("page_text", "bundle price"),
                        "evidence_refs": ["ev_condition"],
                    },
                    {
                        "observation_id": "po_subscription",
                        "price_role": "subscription",
                        "value": "219.90",
                        "currency": "RUB",
                        "source_label": "Цена по подписке",
                        "source_context": {
                            "page": "product_detail",
                            "component": "subscription_price",
                            "source_field": "subscription",
                            "raw_text": "219,90 ₽ по подписке",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "condition_ref": "cond_subscription",
                        "association_status": "linked",
                        "source_locator": locator("page_text", "subscription price"),
                        "evidence_refs": ["ev_condition"],
                    },
                ]
            )
            # Some sources do not expose a promo price. The synthetic
            # multiple-prices fixture adds one so every retailer exercises the
            # same set of price roles.
            if not any(
                item["observation_id"] == "po_promo"
                for item in snapshot["price_observations"]
            ):
                snapshot["price_observations"].append(
                    {
                        "observation_id": "po_promo",
                        "price_role": "promo",
                        "value": "99.90",
                        "currency": "RUB",
                        "source_label": "Цена по акции",
                        "source_context": {
                            "page": "product_detail",
                            "component": "promo_price",
                            "source_field": "promo",
                            "raw_text": "99,90 ₽ по акции",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "condition_ref": "cond_loyalty",
                        "association_status": "linked",
                        "source_locator": locator("page_text", "promo price"),
                        "evidence_refs": ["ev_condition"],
                    }
                )
            # The linked loyalty condition covers loyalty and the promotional
            # observation.
            linked_ids = ["po_loyalty"]
            if any(
                item["observation_id"] == "po_promo"
                for item in snapshot["price_observations"]
            ):
                linked_ids.insert(0, "po_promo")
            loyalty_condition["linked_observation_ids"] = linked_ids
            snapshot["condition_evidence"].extend(
                [
                    {
                        "condition_id": "cond_quantity",
                        "condition_type": "quantity_threshold",
                        "text": "Цена при покупке 2 шт.",
                        "normalized": {"min_quantity": "2", "unit": "pcs"},
                        "association_status": "linked",
                        "linked_observation_ids": ["po_bundle"],
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "source_locator": locator("page_text", "bundle condition"),
                        "evidence_refs": ["ev_condition"],
                    },
                    {
                        "condition_id": "cond_subscription",
                        "condition_type": "subscription",
                        "text": "Цена по подписке",
                        "normalized": None,
                        "association_status": "linked",
                        "linked_observation_ids": ["po_subscription"],
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "source_locator": locator("page_text", "subscription condition"),
                        "evidence_refs": ["ev_condition"],
                    },
                ]
            )
        else:  # promo_conditions
            if not any(
                item["observation_id"] == "po_promo"
                for item in snapshot["price_observations"]
            ):
                snapshot["price_observations"].append(
                    {
                        "observation_id": "po_promo",
                        "price_role": "promo",
                        "value": "149.90",
                        "currency": "RUB",
                        "source_label": "Цена по акции",
                        "source_context": {
                            "page": "product_detail",
                            "component": "synthetic_fixture",
                            "source_field": "promo",
                            "raw_text": "149,90 ₽ по акции",
                        },
                        "evidence_type": "page_text",
                        "collected_at": COLLECTED_AT,
                        "condition_ref": "cond_loyalty",
                        "association_status": "linked",
                        "source_locator": locator("page_text", "promo price"),
                        "evidence_refs": ["ev_condition"],
                    }
                )
            snapshot["price_observations"].append(
                {
                    "observation_id": "po_loyalty",
                    "price_role": "loyalty",
                    "value": "129.90",
                    "currency": "RUB",
                    "source_label": "Цена по карте",
                    "source_context": {
                        "page": "product_detail",
                        "component": "loyalty_price",
                        "source_field": "loyalty",
                        "raw_text": "129,90 ₽ по карте",
                    },
                    "evidence_type": "page_text",
                    "collected_at": COLLECTED_AT,
                    "condition_ref": "cond_loyalty",
                    "association_status": "linked",
                    "source_locator": locator("page_text", "loyalty price"),
                    "evidence_refs": ["ev_condition"],
                }
            )
            linked_ids = ["po_loyalty"]
            if any(
                item["observation_id"] == "po_promo"
                for item in snapshot["price_observations"]
            ):
                linked_ids.insert(0, "po_promo")
            loyalty_condition["linked_observation_ids"] = linked_ids
            snapshot["condition_evidence"].append(
                {
                    "condition_id": "cond_ambiguous",
                    "condition_type": "quantity_threshold",
                    "text": "Скидка по карте при покупке от 2 шт.",
                    "normalized": None,
                    "association_status": "ambiguous",
                    "evidence_type": "page_text",
                    "collected_at": COLLECTED_AT,
                    "source_locator": locator("page_text", "promo footnote"),
                    "evidence_refs": ["ev_condition"],
                }
            )
        return

    if variant == "declared_identity":
        snapshot["identity"]["identity_status"] = "declared"
        return

    if variant == "recovered_identity":
        identity = snapshot["identity"]
        recovered = str(identity["external_product_id"])
        identity["identity_status"] = "recovered_from_url"
        identity["additional_ids"] = [
            extra
            for extra in identity["additional_ids"]
            if extra.get("kind") not in ("sku", "plu")
        ]
        identity["identity_evidence"] = [
            {
                "evidence_type": "dom_text",
                "locator": locator("url_path", "product URL slug", recovered),
                "observed_value": recovered,
                "note": (
                    "ID recovered from the URL slug; the source did not declare "
                    "product_id, so it is not presented as declared."
                ),
            }
        ]
        payload = snapshot["retailer_payload"]
        source_record = payload.get("source_record")
        if isinstance(source_record, dict):
            source_record.pop("product_id", None)
            source_record.pop("sku", None)
        if "sku" in payload:
            payload["sku"] = None
        snapshot["collection_status"] = "partial"
        snapshot["diagnostics"] = [
            {
                "code": "IDENTITY_RECOVERED_FROM_URL",
                "severity": "warning",
                "message": (
                    "product_id was not declared by the source; the ID was "
                    "recovered from the URL slug and is not presented as "
                    "declared."
                ),
                "field": "$.identity.external_product_id",
                "source_locator": locator("url_path", "product URL slug", recovered),
                "evidence_refs": [],
            }
        ]
        return

    if variant == "range_one_sided":
        block = snapshot["retailer_payload"].get("price_range_as_collected")
        if isinstance(block, dict):
            block["max"] = None
        return

    if variant == "range_null":
        if "price_range_as_collected" in snapshot["retailer_payload"]:
            snapshot["retailer_payload"]["price_range_as_collected"] = None
        snapshot["diagnostics"] = [
            diagnostic
            for diagnostic in snapshot["diagnostics"]
            if diagnostic.get("code") != "PRICE_RANGE_UNRECONCILED"
        ]
        return

    if variant == "missing_external_id":
        identity = snapshot["identity"]
        identity["external_product_id"] = None
        identity["id_value_type"] = None
        identity["additional_ids"] = []
        identity["gtin"] = None
        identity["identity_status"] = "unresolved"
        identity["identity_evidence"] = [
            {
                "evidence_type": "dom_text",
                "locator": locator("url_path", "URL slug without a numeric ID"),
                "observed_value": None,
                "note": "The source page did not expose an external product ID.",
            }
        ]
        snapshot["collection_status"] = "identity_unresolved"
        snapshot["diagnostics"] = [
            {
                "code": "IDENTITY_UNRESOLVED",
                "severity": "error",
                "message": "No external product ID was available in the source.",
                "field": "$.identity.external_product_id",
                "source_locator": locator("url_path", "product URL"),
                "evidence_refs": [],
            }
        ]
        return

    raise ValueError(f"unknown fixture variant {variant!r}")


def build_blocked_snapshot(retailer_key: str = "globus") -> dict[str, Any]:
    """Build a terminal ``blocked`` snapshot with no fake product card."""

    snapshot = build_snapshot(
        retailer_key,
        snapshot_id=_fixture_snapshot_id(retailer_key, "blocked"),
    )
    cfg = RETAILERS[retailer_key]

    snapshot["product"] = None
    snapshot["price_observations"] = []
    snapshot["condition_evidence"] = []
    snapshot["assets"] = {
        "state": "missing_in_source",
        "images": [],
        "documents": [],
        "source_locator": locator("page_text", "challenge page"),
    }
    snapshot["availability"] = {
        "status": "not_extracted",
        "source_status_text": None,
        "orderable": None,
        "quantity": None,
        "quantity_unit": None,
        "store_scope": "unknown",
        "source_locator": locator("page_text", "challenge page"),
    }
    snapshot["store_context"].pop("evidence_refs", None)
    snapshot["identity"] = {
        "retailer_key": retailer_key,
        "external_product_id": None,
        "id_value_type": None,
        "additional_ids": [],
        "gtin": None,
        "source_url": cfg["url"],
        "identity_status": "unresolved",
        "identity_evidence": [],
    }
    snapshot["source"]["catalog_reference"] = None

    blocked_raw = json.dumps(
        {"synthetic": True, "retailer": retailer_key, "status": "blocked"},
        ensure_ascii=False,
        sort_keys=True,
    )
    snapshot["evidence"] = [
        evidence(
            "ev_access_blocked",
            "page_text",
            "challenge page",
            "Access blocked by anti-bot protection.",
            url=cfg["url"],
        )
    ]
    snapshot["raw_evidence"] = [
        {
            "evidence_id": "raw_1",
            "content_type": "application/json",
            "content": blocked_raw,
            "sha256": _sha(blocked_raw),
            "byte_length": len(blocked_raw.encode("utf-8")),
            "truncated": False,
            "source_locator": locator("page_text", "blocked response excerpt"),
            "note": (
                "Synthetic blocked-attempt evidence; no product card, cookies "
                "or headers."
            ),
        }
    ]
    snapshot["source"]["raw_evidence_refs"] = ["raw_1"]
    snapshot["collection_status"] = "blocked"
    snapshot["diagnostics"] = [
        {
            "code": "ACCESS_BLOCKED",
            "severity": "error",
            "message": (
                "The source returned an anti-bot challenge; no product card "
                "was extracted."
            ),
            "field": "$.collection_status",
            "source_locator": locator("page_text", "challenge page"),
            "evidence_refs": ["ev_access_blocked"],
        }
    ]
    return seal_snapshot(snapshot)


def build_invalid_snapshot(
    kind: str, base_retailer: str = "globus"
) -> dict[str, Any] | str:
    snapshot = build_snapshot(base_retailer)
    if kind == "unknown_retailer":
        snapshot["retailer_key"] = "lenta"
        snapshot["identity"]["retailer_key"] = "lenta"
        snapshot["source"]["retailer_key"] = "lenta"
        snapshot["retailer_payload"]["retailer_key"] = "lenta"
    elif kind == "wrong_schema_version":
        snapshot["schema_version"] = "9.9.9"
    elif kind == "wrong_contract":
        snapshot["contract"] = "other.product-details"
    elif kind == "invalid_external_id_type":
        snapshot["identity"]["external_product_id"] = "000000000000746791_ST"
        snapshot["identity"]["id_value_type"] = "integer"
    elif kind == "invalid_url":
        snapshot["identity"]["source_url"] = "http://evil.example/product/1"
        snapshot["source"]["source_url"] = "http://evil.example/product/1"
    elif kind == "wrong_currency":
        snapshot["price_observations"][0]["currency"] = "USD"
    elif kind == "negative_price":
        snapshot["price_observations"][0]["value"] = "-1.00"
    elif kind == "non_numeric_price":
        snapshot["price_observations"][0]["value"] = "12,50"
    elif kind == "naive_timestamp":
        snapshot["collected_at"] = "2026-12-08T10:00:00"
    elif kind == "ambiguous_condition_link":
        snapshot["price_observations"][0]["association_status"] = "linked"
        snapshot["price_observations"][0]["condition_ref"] = "cond_loyalty"
        # The condition points at a different observation, so the link is
        # intentionally inconsistent even though the schema is satisfied.
        for cond in snapshot["condition_evidence"]:
            if cond["condition_id"] == "cond_loyalty":
                cond["linked_observation_ids"] = ["po_promo"]
    elif kind == "duplicate_image_id":
        snapshot["assets"]["images"][1]["asset_id"] = snapshot["assets"]["images"][0]["asset_id"]
    elif kind == "duplicate_image_position":
        snapshot["assets"]["images"][1]["position"] = snapshot["assets"]["images"][0]["position"]
    elif kind == "incompatible_payload":
        snapshot["retailer_payload"]["orange_loyalty_points"] = 70
    elif kind == "bool_as_integer":
        snapshot = build_snapshot("tvoydom")
        snapshot["retailer_payload"]["stock_limit"] = True
    elif kind == "numeric_id_silently_stringified":
        snapshot = build_snapshot("chizhik")
        snapshot["identity"]["external_product_id"] = "4424136"
        # id_value_type remains "integer": the validator must reject the
        # mismatch instead of silently accepting a stringified numeric ID.
    elif kind == "price_range_reversed":
        snapshot = build_snapshot("dixy")
        snapshot["retailer_payload"]["price_range_as_collected"] = {
            "min": "200.00",
            "max": "100.00",
            "role": "unreconciled",
        }
    elif kind == "recovered_identity_conflict":
        snapshot = build_snapshot("dixy", "recovered_identity")
        snapshot["identity"]["additional_ids"].append(
            {
                "kind": "sku",
                "value": "9999999999",
                "value_type": "string",
                "source_locator": locator("json_ld", "sku", "9999999999"),
            }
        )
    elif kind == "recovered_id_as_declared":
        snapshot = build_snapshot("dixy", "recovered_identity")
        recovered = str(snapshot["identity"]["external_product_id"])
        snapshot["retailer_payload"]["source_record"]["product_id"] = recovered
        snapshot["source"]["catalog_reference"]["record_hash"] = (
            compute_catalog_record_hash(
                snapshot["retailer_payload"]["source_record"]
            )
        )
    elif kind == "recovered_without_url_evidence":
        snapshot = build_snapshot("dixy", "recovered_identity")
        recovered = str(snapshot["identity"]["external_product_id"])
        snapshot["identity"]["identity_evidence"][0]["locator"] = locator(
            "json_ld", "identity.external_product_id", recovered
        )
    elif kind == "recovered_invalid_url":
        snapshot = build_snapshot("dixy", "recovered_identity")
        bad_url = "http://dixy.ru/product/recovered-2000538475/"
        snapshot["identity"]["source_url"] = bad_url
        snapshot["source"]["source_url"] = bad_url
    elif kind == "invalid_snapshot_id":
        snapshot = build_snapshot("globus")
        snapshot["snapshot_id"] = "snap_globus_legacy_20261208T100000Z"
    elif kind == "invalid_schema_version_semver":
        snapshot = build_snapshot("globus")
        snapshot["schema_version"] = "1.0"
    elif kind == "missing_schema_version":
        snapshot = build_snapshot("globus")
        snapshot.pop("schema_version", None)
    elif kind == "unsupported_schema_major":
        snapshot = build_snapshot("globus")
        snapshot["schema_version"] = "2.0.0"
    elif kind == "corrupted_json":
        return '{"contract": "grocery.product-details", "retailer_key": '
    else:
        raise ValueError(f"unknown invalid fixture kind {kind!r}")
    return seal_snapshot(snapshot)


VALID_VARIANTS = [
    "full",
    "partial",
    "no_image",
    "no_composition",
    "no_current_price",
    "multiple_prices",
    "promo_conditions",
    "gallery",
    "missing_external_id",
    "declared_identity",
    "recovered_identity",
    "range_one_sided",
    "range_null",
]

INVALID_KINDS = [
    "unknown_retailer",
    "wrong_schema_version",
    "wrong_contract",
    "invalid_external_id_type",
    "invalid_url",
    "wrong_currency",
    "negative_price",
    "non_numeric_price",
    "naive_timestamp",
    "ambiguous_condition_link",
    "duplicate_image_id",
    "duplicate_image_position",
    "incompatible_payload",
    "bool_as_integer",
    "numeric_id_silently_stringified",
    "price_range_reversed",
    "recovered_identity_conflict",
    "recovered_id_as_declared",
    "recovered_without_url_evidence",
    "recovered_invalid_url",
    "invalid_snapshot_id",
    "invalid_schema_version_semver",
    "missing_schema_version",
    "unsupported_schema_major",
    "corrupted_json",
]


def write_fixtures() -> None:
    VALID_DIR.mkdir(parents=True, exist_ok=True)
    INVALID_DIR.mkdir(parents=True, exist_ok=True)

    for retailer in RETAILERS:
        path = VALID_DIR / f"{retailer}_full.json"
        path.write_text(
            json.dumps(
                build_snapshot(
                    retailer,
                    "full",
                    snapshot_id=_fixture_snapshot_id(retailer, "full"),
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # One static scenario fixture per retailer, rotating the required positive
    # cases. Tests additionally build every variant for every retailer in memory.
    static_variants = {
        "auchan": "no_current_price",
        "chizhik": "no_image",
        "dixy": "no_composition",
        "globus": "gallery",
        "magnit": "missing_external_id",
        "perekrestok": "multiple_prices",
        "pyaterochka": "promo_conditions",
        "tvoydom": "partial",
        "verny": "full",
    }
    for retailer, variant in static_variants.items():
        path = VALID_DIR / f"{retailer}_{variant}.json"
        path.write_text(
            json.dumps(
                build_snapshot(
                    retailer,
                    variant,
                    snapshot_id=_fixture_snapshot_id(retailer, variant),
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ADR-1 / ADR-2 / ADR-6 scenario fixtures.
    extra_valid = {
        "dixy_declared": ("dixy", "declared_identity"),
        "dixy_recovered_from_url": ("dixy", "recovered_identity"),
        "dixy_unresolved": ("dixy", "missing_external_id"),
        "dixy_range_one_sided": ("dixy", "range_one_sided"),
        "dixy_range_null": ("dixy", "range_null"),
    }
    for filename, (retailer, variant) in extra_valid.items():
        path = VALID_DIR / f"{filename}.json"
        path.write_text(
            json.dumps(
                build_snapshot(
                    retailer,
                    variant,
                    snapshot_id=_fixture_snapshot_id(retailer, variant),
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    blocked_path = VALID_DIR / "blocked_access.json"
    blocked_path.write_text(
        json.dumps(build_blocked_snapshot("globus"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for kind in INVALID_KINDS:
        payload = build_invalid_snapshot(kind)
        path = INVALID_DIR / f"{kind}.json"
        if isinstance(payload, str):
            path.write_text(payload, encoding="utf-8")
        else:
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )


if __name__ == "__main__":
    write_fixtures()
    print(f"wrote fixtures to {FIXTURES}")
