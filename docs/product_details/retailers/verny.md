# `verny` — Верный

| | |
| :--- | :--- |
| Схема | [`retailers/verny.schema.json`](../../../contracts/product_details/v1/retailers/verny.schema.json) |
| Пример | [`verny_full.json`](../../../tests/product_details/fixtures/valid/verny_full.json) |
| Источник | API мобильного приложения (`apptrade.ivoin.ru`, `app.verno-dostavka.ru`) |
| `access_mode` | `http_api` |
| Товарный ID | UUID (`goods_id`) |
| URL | `https://verno-dostavka.ru/product/<uuid>` |
| Алиас | `verno` → канонический `verny` |

## Идентичность

`external_product_id` — UUID строкой. `item_code` — код товара приложения
(не GTIN). `store_id` обязателен: цены привязаны к выбранному магазину.
`category_uuid` — UUID категории.

## Поля payload

Обязательные: `retailer_key`, `source_price_mapping`, `source_record`,
`store_id`.

Дополнительно: `item_code`, `category_uuid`, `unit`, `source_unit`,
`price_for_unit`, `weight_price_normalized`, `normalization`.

## Цены и нормализация

| Роль | Источник |
| :--- | :--- |
| regular | `price_for_unit` |
| current | `with_sale` |
| promo | `with_sale`, если ниже `price_for_unit` |
| old | `price_for_unit` |
| unit | `unit` |

Весовые товары API отдаёт в **рублях за грамм**. Сборщик пересчитывает в
рубли за килограмм (`unit: "кг"`), а контракт фиксирует это в
`normalization`:

```json
{
  "from_unit": "г",
  "to_unit": "кг",
  "factor": "1000",
  "basis": "API price is RUB per gram; snapshot converts to RUB per kg"
}
```

`weight_price_normalized: true` означает, что цена уже пересчитана. Нельзя
сравнивать такую цену с ценой за грамм без обратного пересчёта.

## Категории, медиа, наличие

- `category_path` строится по дереву `category_ids` (parent_id); это
  `verified`.
- Изображение — `main_image` (primary); галерея не собирается.
- Наличие: `stocks` из delivery API (`max_count`), `stock_limit`.
- Контекст магазина: `store_id` из адреса/приложения; регион — из
  `X-Region-City-Id` на уровне запроса.

## Известные пробелы

Описание, состав, КБЖУ, аллергены, рейтинг/отзывы, галерея, GTIN,
структурированные промо-условия, цена по карте/подписке/количество.
Требуется SMS-авторизация для получения токенов; токены в снимок не
попадают.
