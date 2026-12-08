# `dixy` — Дикси

| | |
| :--- | :--- |
| Схема | [`retailers/dixy.schema.json`](../../../contracts/product_details/v1/retailers/dixy.schema.json) |
| Пример | [`dixy_full.json`](../../../tests/product_details/fixtures/valid/dixy_full.json) |
| Источник | DOM-каталог + JSON-LD карточки (`dixy_details.py`) |
| `access_mode` | `json_ld` |
| Товарный ID | строка (артикул/SKU), иногда отсутствует в каталожной строке |
| URL | `https://dixy.ru/product/<slug>-<id>/` |

## Идентичность

`product_id` — строка; ведущие нули и суффиксы сохраняются. В каталожной
выгрузке часть строк исторически без ID; detail-сборщик восстанавливает его
из `sku`/JSON-LD. Поэтому идентичность всей выгрузки — `partial`, а
конкретной восстановленной карточки — `verified`/`recovered_from_url` по
факту evidence.

Восстановленный ID нельзя выдавать за исходный `product_id`: используйте
`declared`, `recovered_from_url` или `unresolved` и обязательно фиксируйте
`identity_evidence` ([ADR-2](../ADR-001-snapshots-v1.md#adr-2-идентификаторы-старых-товаров-дикси-без-product_id)).
Fixtures для `declared`/`recovered_from_url` пока отсутствуют — это
зафиксированный пробел покрытия.

`retailer_payload.product_key` — путь карточки, обязателен.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`product_key`.

Дополнительно: `category_name`, `breadcrumbs_raw`, `stores_count`, `sku`,
`price_currency`, `price_range_as_collected`, `price_old`, `rating_raw`,
`badge`, `detail_source` (`json_ld` / `dom` / `api`).

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | не утверждается из `price_max` без reconciliation |
| current | `offers.price` из JSON-LD detail-слоя, если карточка деталей получена |
| promo | не утверждается из `price_min` без reconciliation |
| old | `price_old` (зачёркнутая), если источник её дал |

`price_min`/`price_max` вычисляются из чисел в элементах карточки с классом
`price`; это **не** готовое разбиение «обычная/акционная». Поэтому в payload
диапазон хранится с `role: "unreconciled"`, а `price_min` не становится
`current` автоматически.

## Категории и детали

- Каталог: `category_slug` + `category_name`.
- Детали: `breadcrumbs` из JSON-LD/DOM.
- `description`, `brand`, `sku`, `rating`, `reviews_count` — из JSON-LD
  detail-слоя (покрытие 3 302 из 15 311 на дату обследования).

## Медиа и наличие

- Изображение — только primary из каталога; галерея не собирается.
- `stores_count` («В наличии в N магазинах») — прокси доступности, не
  выбранный магазин. `store_context` остаётся неполным.

## Известные пробелы

Состав, КБЖУ, аллергены, галерея, точный магазин/регион, цена по карте,
подписка, цена за количество, структурированные промо-условия.
