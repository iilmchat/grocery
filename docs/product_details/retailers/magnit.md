# `magnit` — Магнит

| | |
| :--- | :--- |
| Схема | [`retailers/magnit.schema.json`](../../../contracts/product_details/v1/retailers/magnit.schema.json) |
| Пример | [`magnit_full.json`](../../../tests/product_details/fixtures/valid/magnit_full.json) |
| Источник | Webgate API `magnit.ru/webgate/v2/goods/search` |
| `access_mode` | `http_api` |
| Товарный ID | строка (`productId`) |
| URL | `https://magnit.ru/product/<id>-<seoCode>` |

## Идентичность

`external_product_id` — строка. `store_code` (например, `992301`) обязателен
в payload. `seo_code` — часть URL, не заменяет ID.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`store_code`.

Дополнительно: `category_id` (строка), `stock_limit`, `rating`,
`promo_old_price`, `seo_code`, `gallery_urls`.

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | `promotion.oldPrice` или `price` |
| current | `price` |
| promo | `price`, если `promotion.oldPrice` |
| old | `promotion.oldPrice` |

API отдаёт цены в копейках; `source_amount_scale` фиксирует это. `rating`
берётся из `ratings.rating`; количество отзывов текущий сборщик не сохраняет.

## Категории и медиа

- `category_id` — числовой ID в виде **строки** (как в источнике).
- Названия категорий подтягиваются справочником `category_names_magnit.json`
  (частичное покрытие), поэтому путь категорий — `partial`.
- В API есть `gallery` (массив URL), но текущий сборщик берёт только первое
  изображение; `gallery_urls` фиксирует доступные URL без потери.

## Наличие и акции

- `in_stock` = `quantity > 0`; `stock_limit` = `quantity`.
- `promotion.oldPrice` даёт старую цену; структурированное условие акции
  (сроки/порог) не собирается.

## Известные пробелы

Бренд, описание, состав, КБЖУ, аллергены, количество отзывов, числовая цена
за единицу, цена по карте/подписке/за количество, полная галерея с порядком.
