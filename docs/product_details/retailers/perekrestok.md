# `perekrestok` — Перекрёсток

| | |
| :--- | :--- |
| Схема | [`retailers/perekrestok.schema.json`](../../../contracts/product_details/v1/retailers/perekrestok.schema.json) |
| Пример | [`perekrestok_full.json`](../../../tests/product_details/fixtures/valid/perekrestok_full.json) |
| Источник | DOM-каталог X5 (`perekrestok_collect_v3.py`) |
| `access_mode` | `browser_dom` |
| Товарный ID | строка (`product-card-<id>`) |
| URL | `https://www.perekrestok.ru/product/<slug>--<id>` |

## Идентичность

`external_product_id` — строка из `data-qa="product-card-<id>"`. Это ID
карточки в каталоге; он не превращается в число. `category_slug` обязателен.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`category_slug`.

Дополнительно: `badge`, `price_range_as_collected`, `dom_price_candidates`,
`x5_family: true`.

## Цены

Сборщик собирает все кандидаты из:

1. `meta[itemprop="price"]`;
2. `[data-qa="price-tag-rubles"]` + `pennies`;
3. fallback — числа рядом с `₽`.

Затем сохраняет `min`/`max`. В контракте:

| Роль | Источник |
| :--- | :--- |
| current | не утверждается из `price_min` без reconciliation |
| regular | не утверждается из `price_max` без reconciliation |
| old | не утверждается из `price_max` без reconciliation |
| promo | не утверждается из `price_min` без reconciliation |

Диапазон в payload помечен `role: "unreconciled"`: без отдельного правила
reconciliation нельзя утверждать, что `min` — акция, а `max` — обычная цена.
Если роли не подтверждены, снимок может содержать пустой
`price_observations` и только `price_range_as_collected`.

## Категории, медиа, наличие

- Категория — только `category_slug`; полного пути в товарной строке нет.
- Изображение — primary из карточки; галерея не собирается.
- Наличие/остаток в текущем сборщике не фиксируются (`unknown`).
- Контекст магазина/региона не сохраняется.

## Известные пробелы

Рейтинг/отзывы, состав, КБЖУ, аллергены, атрибуты, галерея, точная текущая
цена, цена за единицу, условия акции, цена по карте/подписке/количество.
