# `chizhik` — Чижик

| | |
| :--- | :--- |
| Схема | [`retailers/chizhik.schema.json`](../../../contracts/product_details/v1/retailers/chizhik.schema.json) |
| Пример | [`chizhik_full.json`](../../../tests/product_details/fixtures/valid/chizhik_full.json) |
| Источник | `app.chizhik.club/delivery/api`, магазин `HBBN` |
| `access_mode` | `http_api` |
| Товарный ID | `plu` — **integer** |
| URL | `https://chizhik.club/product/<plu>/` |

## Идентичность

`external_product_id` — целое `plu`, `id_value_type: "integer"`.
`retailer_payload.plu` дублирует его как source-specific поле; магазин
`store_id: "HBBN"` обязателен.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`, `plu`,
`store_id`.

Дополнительно: `price_regular`, `promo_price`, `promo_source_field`
(`discount` / `cpd_promo_price` / `markdown`), `promo_label`, `stock_limit`,
`max_qty_per_order`, `orange_loyalty_points`, `property_clarification`, `uom`,
`rating_average`, `rates_count`.

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | `prices.regular` |
| current | `prices.regular`, если нет промо |
| promo | `prices.discount` / `cpd_promo_price` / `markdown` |
| old | не приходит отдельным полем |

`orange_loyalty_points` — **баллы**, не денежная цена. Нельзя записывать их
в `price_observations` с ролью `loyalty`, конвертировать в рубли или включать
в price reconciliation ([ADR-10](../ADR-001-snapshots-v1.md#adr-10-orange_loyalty_points-чижика)).

## Категории и медиа

- `category_path` содержит только верхнюю категорию (partial).
- `uom` — единица цены/товара.
- `property_clarification` (например, «300 г») помогает фасовке.
- Изображение — только первое из `image_links.normal`; галерея не собирается.

## Наличие

`in_stock` = `is_available`; `stock_limit` — остаток, если пришёл.
`max_qty_per_order` — ограничение заказа.

## Известные пробелы

Описание, состав, КБЖУ, аллергены, бренд, галерея, структурированные условия
акции, цена по карте как деньги, GTIN — `unknown`/`unsupported`.
