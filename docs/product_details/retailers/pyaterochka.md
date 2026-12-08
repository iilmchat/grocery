# `pyaterochka` — Пятёрочка (`5ka`)

| | |
| :--- | :--- |
| Схема | [`retailers/pyaterochka.schema.json`](../../../contracts/product_details/v1/retailers/pyaterochka.schema.json) |
| Пример | [`pyaterochka_full.json`](../../../tests/product_details/fixtures/valid/pyaterochka_full.json) |
| Источник | DOM-каталог X5 (`pyaterochka_collect_v3.py`) + detail-сборщик |
| `access_mode` | `browser_dom` |
| Товарный ID | строка (`PLU`) |
| URL | `https://5ka.ru/product/<slug>--<plu>/` |
| Алиасы | `5ka`, `x5` → канонический `pyaterochka` |

## Идентичность

`external_product_id` — строка PLU. `category_slug` обязателен. `plu`
дублируется в payload как source-specific строка; SAP-код (`35XY`) — на
уровне выгрузки/сети, не товара.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`category_slug`.

Дополнительно: `plu`, `sap_code`, `badge`, `price_range_as_collected`,
`dom_price_candidates`, `x5_family: true`.

## Цены

| Роль | Источник |
| :--- | :--- |
| current | не утверждается из `price_min` без reconciliation |
| regular | не утверждается из `price_max` без reconciliation |
| old | не утверждается из `price_max` без reconciliation |
| promo | не утверждается из `price_min` без reconciliation |

Как и у Перекрёстка, `min`/`max` — результат сбора кандидатов, а не готовое
разделение ролей; в payload стоит `role: "unreconciled"`, а `price_min` не
становится `current` автоматически.

## Детали карточки

`pyaterochka_details.py` дополнительно извлекает из DOM:

- галерею (`image_gallery`, позиции, alt),
- состав (regex от «Состав»),
- КБЖУ (`nutrition`),
- атрибуты (`Вес`, `Срок хранения`, `Условия хранения`, `Бренд`),
- рейтинг/количество оценок из текста,
- `details_text` (сырой текст до 20 000 символов).

`description` в detail-записи намеренно `null`: текст живёт в `details_text`.
Покрытие detail-слоя неполное; это `partial`, а не `verified` для всей сети.

## Категории, медиа, наличие

- Категория — только `category_slug`.
- В каталоге — primary image; в detail-сборщике — галерея.
- Наличие/остаток в текущем каталоге не фиксируются (`unknown`).
- Контекст магазина не сохраняется.

## Известные пробелы

Точная текущая/обычная цена без reconciliation, бренд как отдельное поле,
КБЖУ для всех товаров, аллергены, числовая цена за единицу, условия акции,
цена по карте/подписке/количество.
