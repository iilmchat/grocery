# `auchan` — Ашан

| | |
| :--- | :--- |
| Схема | [`retailers/auchan.schema.json`](../../../contracts/product_details/v1/retailers/auchan.schema.json) |
| Пример | [`auchan_full.json`](../../../tests/product_details/fixtures/valid/auchan_full.json) |
| Источник | API `/v3/catalog/products/` через Camoufox (Qrator) |
| `access_mode` | `http_api` |
| Товарный ID | `productId` — **integer** |
| URL | `https://www.auchan.ru/product/<code>/` |

## Идентичность

`external_product_id` — целое число (`productId`),
`id_value_type: "integer"`. Slug карточки (`code`) хранится отдельно в
`retailer_payload.product_code`, а не подменяет ID. Числовой ID не
превращается в строку.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`product_code`.

Дополнительно:

- `price_per` — `weight_kg`, `item`, `piece`, `weight_100g`, `liter`;
- `discount_percent` — 0..100;
- `rating`, `reviews_count`;
- `badges` — тексты/коды бейджей;
- `stock_not_available` — `stock.not_available`;
- `merchant_id`.

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | `oldPrice.value` |
| current | `price.value` |
| promo | `price.value` при наличии `discountPercent` |
| old | `oldPrice.value` |
| unit price | `price.per` (строка, не число) |

`price_min/max` в текущей выгрузке — производные от current/old, но в
контракте диапазон не становится автоматически текущей ценой.

## Категории и медиа

- `category_path` — названия из `categoryCodes` (сеть → подкатегория).
- `category_slug` — код каталога, из которого пришёл товар.
- Изображение — только `catalogImageUrl` (primary). Галерея не собирается.

## Наличие и акции

- `available`/`not_available`: `active` и `stock.not_available`.
- Промо-механика выражается `discountPercent` и бейджами; структурированных
  условий (сроки, порог количества) текущий сборщик не даёт.

## Известные пробелы

Состав, КБЖУ, аллергены, описание, бренд-описание, галерея, цена по карте,
подписка, цена за количество — `unknown`/`unsupported` до отдельной проверки.
