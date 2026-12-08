# `globus` — Глобус

| | |
| :--- | :--- |
| Схема | [`retailers/globus.schema.json`](../../../contracts/product_details/v1/retailers/globus.schema.json) |
| Пример | [`globus_full.json`](../../../tests/product_details/fixtures/valid/globus_full.json) |
| Источник | BFF API `catalog:product-list` (`online.globus.ru`) |
| `access_mode` | `http_api` |
| Товарный ID | строка вида `000000000000746791_ST` |
| URL | `https://online.globus.ru/products/<slug>/` |

## Идентичность

`external_product_id` — строка с ведущими нулями и суффиксом `_ST`;
`id_value_type: "string"`. ID не приводится к числу. `sku` (`746791`)
хранится в `additional_ids` как отдельное свидетельство.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`.

Дополнительно:

- `category_id` — **integer** (например, 20);
- `unit_price_text` — `unit_price_text`, например `1 шт`;
- `package_type` — `piece` / `weight` / `weight-by-piece`;
- `weight_text`, `basket_step` (десятичная строка), `quantity_max`;
- `price_style` — `regular` / `special` / `special+regular_crossed`;
- `order_price` — цена за упаковку (десятичная строка);
- `badges`.

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | `cost` (копейки) |
| current | `price` (копейки) |
| promo | `price`, если `price_representation.style` начинается с `special` |
| old | `cost` |
| unit price | `unit_price_text` (текст, не число) |
| package price | `order_price` (не смешивать с unit price) |

Все суммы приходят в копейках и переводятся в рубли;
`source_amount_scale: "kopecks"` фиксирует это.

## Категории и медиа

- `category_path` — путь по дереву; при повторной встрече путь дополняется.
- `category_id` — ID верхней категории, из которой товар впервые получен.
- Изображение — `preview_image` (primary). Галерея не собирается.

## Наличие и акции

- `in_stock` = `active` из API.
- `badges` — коды бейджей.
- `price_style` фиксирует специальную цену, но не текст условий акции.

## Известные пробелы

Бренд, описание, состав, КБЖУ, аллергены, рейтинг/отзывы, галерея, цена по
карте/подписке, цена за количество — `unknown`/`unsupported`.
