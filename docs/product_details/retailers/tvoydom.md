# `tvoydom` — Твой дом

| | |
| :--- | :--- |
| Схема | [`retailers/tvoydom.schema.json`](../../../contracts/product_details/v1/retailers/tvoydom.schema.json) |
| Пример | [`tvoydom_full.json`](../../../tests/product_details/fixtures/valid/tvoydom_full.json) |
| Источник | внутренний API `tvoydom.ru/api/internal/catalog/<section>` |
| `access_mode` | `http_api` |
| Товарный ID | строка (`id`) |
| URL | `https://tvoydom.ru/catalog/<code>/` |

## Идентичность

`external_product_id` — строка (`id`). `code` — второй идентификатор
источника. `section_id` — числовой ID раздела (**integer**). `barcodes` —
массив строк, строковые штрихкоды не превращаются в числа.

Важно: наличие `barcodes` **не означает**, что значения проверены как GTIN.
Общий модуль
[`validators/identifiers.py`](../../../validators/identifiers.py) проверяет
длину, цифровой состав и контрольную цифру GS1 Mod-10 для `identity.gtin`;
`retailer_payload.barcodes` и `identity.additional_ids` остаются
непроверенными кандидатами, check digit для них намеренно не выполняется.
Автоматического объединения товаров нет
([ADR-5](../ADR-001-snapshots-v1.md#adr-5-gtinean-из-barcodes-и-других-источников)).

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`.

Дополнительно: `code`, `section_id`, `barcodes`, `measure`, `discount`,
`regular_price`, `promo_price`, `available_shops`, `stock_limit`, `rating`
(`value`/`max`/`count`).

## Цены

| Роль | Источник |
| :--- | :--- |
| regular | `price` |
| current | `discountPrice`, если он ниже `price`; иначе `price` |
| promo | `discountPrice` |
| old | `price` |
| unit price | `measure` (текст) |

В `tvoydom_products.json` поля уже приведены: `price` — текущая,
`old_price` — обычная, `promo_price` — акционная. Контракт сохраняет и
`regular_price`, и `promo_price`, чтобы не потерять исходную пару.

## Категории, медиа, наличие

- Категория — числовой `sectionId`; названия подтягиваются справочником
  `category_names_tvoydom.json` (частичное покрытие).
- Изображение — `photo.path` (primary); галерея не собирается.
- Наличие: `canBuy`, `availableShops`, `ecomFilialStock`.
- `available_shops` — количество магазинов, не выбранный магазин.

## Непродовольственные товары

Для чайников, техники и т. п. состав/КБЖУ/аллергены часто
`not_applicable`; материалы (`materials`) могут быть заполнены. Это не
ошибка и не пустая строка.

## Известные пробелы

Точный магазин/регион, галерея с порядком, описание, структурированные
промо-условия, цена по карте/подписке/количество, полный набор GTIN для всех
товаров.
