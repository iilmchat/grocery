# Общий envelope `grocery.product-details` v1

Схема: [`contracts/product_details/v1/envelope.schema.json`](../../contracts/product_details/v1/envelope.schema.json)
Общие определения: [`common.schema.json`](../../contracts/product_details/v1/common.schema.json)
Диалект: JSON Schema **Draft 2020-12**.

Envelope одинаков для всех сетей. Различия источников живут в
`retailer_payload` и подключаются по `retailer_key` через `$ref` на
`retailers/<key>.schema.json`.

Архитектурные решения, влияющие на envelope, зафиксированы в
[ADR-001-snapshots-v1.md](ADR-001-snapshots-v1.md). ADR — источник решений;
эта страница описывает фактическую структуру v1.

## Обязательные поля верхнего уровня

| Поле | Тип | Назначение |
| :--- | :--- | :--- |
| `contract` | string, const `grocery.product-details` | стабильный идентификатор контракта |
| `schema_version` | SemVer string, канонически `1.0.0` | версия контракта (ADR-7); MAJOR — первый компонент, поддерживаемые версии — в registry |
| `collector_version` | semver string | версия сборщика |
| `retailer_key` | enum из 9 канонических ключей | торговая сеть |
| `snapshot_id` | UUIDv4 string | ID события получения данных (ADR-6); новая попытка — новый UUID, это не content hash |
| `collected_at` | RFC 3339 с timezone | время получения снимка |
| `identity` | object | идентичность товара |
| `store_context` | object | один магазин/регион/общесетевой контекст (ADR-8) |
| `source` | object | URL, время, catalog reference, locator |
| `product` | object или `null` | характеристики товара; `null` допустим для неуспешного сбора (ADR-6) |
| `price_observations` | array | наблюдения цен |
| `condition_evidence` | array | условия покупки/акций |
| `availability` | object | наличие и заказ |
| `assets` | object | изображения и документы |
| `retailer_payload` | object | поля конкретной сети |
| `collection_status` | enum | результат извлечения |
| `diagnostics` | array | предупреждения/ошибки/качество |
| `evidence` | array | locators и свидетельства источника |
| `raw_evidence` | array, опционально | inline-фрагменты; внешняя storage policy ADR-3 не реализована |
| `integrity` | object | SHA-256 снимка |

`additionalProperties: false` — неизвестные поля отклоняются, а не
игнорируются. Для сети действует отдельная схема payload.

## Состояния отсутствия

Для групп `product.*`, где значение может отсутствовать, используется
обёртка:

```json
{ "state": "missing_in_source" }
```

Допустимые состояния:

| Состояние | Смысл |
| :--- | :--- |
| `present` | значение реально получено; `value`/`items` обязательны |
| `missing_in_source` | источника страница/API не содержит поле |
| `unknown` | значение неизвестно, но нельзя утверждать, что его нет |
| `not_applicable` | поле не применимо к товару (например, КБЖУ для чайника) |
| `not_extracted` | значение есть, но сборщик его не извлекал |
| `extraction_error` | извлечение выполнялось и завершилось ошибкой |

Правила:

- `present` не может содержать пустую строку/пустой список.
- Для отсутствующего значения **нельзя** использовать `""`, `0`, `false` или
  `null` вместо состояния.
- Отсутствие поля в снимке не доказывает отсутствие характеристики у товара.
- `product` требует все основные группы (`brand`, `description`, `category`,
  `composition`, `nutrition`, `allergens`, `attributes`, `packaging`,
  `reviews`) — именно чтобы состояние было явным.

## `identity`

```json
{
  "retailer_key": "globus",
  "external_product_id": "000000000000746791_ST",
  "id_value_type": "string",
  "additional_ids": [
    {
      "kind": "sku",
      "value": "746791",
      "value_type": "string",
      "source_locator": { "kind": "api_field", "locator": "items[0].id" }
    }
  ],
  "gtin": null,
  "source_url": "https://online.globus.ru/products/...",
  "identity_status": "verified",
  "identity_evidence": [
    {
      "evidence_type": "api_field",
      "locator": { "kind": "api_field", "locator": "items[0].id" },
      "observed_value": "000000000000746791_ST",
      "note": "ID taken directly from the source field"
    }
  ]
}
```

Правила:

- `external_product_id` — `string`, `integer` или `null`; тип сохраняется в
  `id_value_type`. Числовые ID не превращаются в строки, строковые — в числа.
- Ведущие нули и суффиксы сохраняются как есть.
- Одинаковые ID в разных сетях — разные товары.
- `identity_status` (см. [ADR-2](ADR-001-snapshots-v1.md#adr-2-идентификаторы-старых-товаров-дикси-без-product_id)):
  - `verified` — ID подтверждён полем источника/JSON-LD;
  - `declared` — ID явно объявлен источником, но без дополнительной сверки;
  - `recovered_from_url` — ID восстановлен из URL по утверждённому правилу;
    **не** даёт `success` и не считается исходным `product_id`;
  - `unresolved` — внешнего ID нет;
  - `conflicted` — несколько ID противоречат друг другу.
- Если ID отсутствует, `external_product_id` и `id_value_type` — `null`,
  статус — `unresolved`; название или URL не подменяют ID.
- Для `recovered_from_url` обязателен `url_path` locator в
  `identity_evidence`, а его `observed_value` должен совпадать с
  восстановленным ID; отсутствие исходного поля остаётся различимым через
  статус. Восстановленный ID не записывается в `source_record.product_id`.
- `conflicted` требует минимум два различных кандидата среди
  `external_product_id` и `additional_ids`; статус не выставляется «на всякий
  случай».
- GTIN/EAN проверяется по длине, цифровому составу и контрольной цифре GS1
  Mod-10 **для `identity.gtin`** (общий модуль
  [`validators/identifiers.py`](../../validators/identifiers.py)). Ведущие нули
  сохраняются, значение никогда не приводится к `int`. `barcodes` в payload и
  `additional_ids` — непроверенные кандидаты: check digit для них намеренно не
  выполняется, автоматического объединения товаров нет (см.
  [ADR-5](ADR-001-snapshots-v1.md#adr-5-gtinean-из-barcodes-и-других-источников)).

## `store_context`

```json
{
  "channel": "delivery",
  "store_id": "HBBN",
  "store_key_type": "store_code",
  "store_name": "Синтетический магазин",
  "region": { "code": "RU-KDA", "name": "Краснодарский край", "city": "Краснодар" },
  "price_zone": "synthetic",
  "currency_context": "RUB"
}
```

`channel`: `online`, `offline`, `delivery`, `pickup`, `unknown`.
Валюта контекста обязательна; все цены должны быть в этой валюте.
Опциональные `source_locator`/`evidence_refs` фиксируют, откуда взят
магазинный/региональный контекст.

Один snapshot описывает **один** контекст: конкретный магазин, регион или
общесетевую область. Несколько магазинов/регионов не объединяются в один
snapshot; сравнение выполняется над несколькими snapshots
([ADR-8](ADR-001-snapshots-v1.md#adr-8-область-действия-одного-snapshot)).

## `source`

```json
{
  "source_url": "https://online.globus.ru/products/...",
  "fetched_at": "2026-12-08T09:59:58+00:00",
  "retailer_key": "globus",
  "catalog_reference": {
    "catalog_id": "20",
    "catalog_url": "https://online.globus.ru/catalog/",
    "category_path": ["Акции", "Бакалея", "Здоровый выбор"],
    "record_hash": "sha256:...",
    "record_locator": { "kind": "catalog_record", "locator": "source row" }
  },
  "record_locator": { "kind": "api_field", "locator": "items[0]" },
  "collector_version": "0.1.0",
  "access_mode": "http_api",
  "raw_evidence_refs": []
}
```

`record_hash` — SHA-256 канонического JSON исходной записи
(`retailer_payload.source_record`), если запись сохранена. Это позволяет
проверить, что raw record не изменён.

## `product`

Для `success`/`partial` `product` — объект с непустым `name`. Для неуспешных
статусов (`not_found`, `blocked`, `parse_error`, `network_error`, ...)
допустимо `product: null`: нельзя выдумывать название товара ради заполнения
поля.

У `name` есть опциональные `name_source_locator` и `name_evidence_refs`,
чтобы название тоже было проверяемым.

Основные поля: `name` (обязательное для карточки), `brand`, `description`,
`manufacturer_code`, `country_of_origin`, `shelf_life`,
`storage_conditions`, `category`, `composition`, `materials`, `nutrition`,
`allergens`, `attributes`, `packaging`, `reviews`.

- `category.path` — путь категорий; `retailer_category_ids` сохраняет
  исходные числовые/строковые ID без нормализации.
- `nutrition.items` — `name`, `amount` (десятичная строка), `unit`.
- `packaging.net_content` — `value` + `unit` (`g`, `kg`, `ml`, `l`, `pcs`,
  `m`, `m2`, `other`).
- `reviews` — рейтинг, шкала, количество, аспекты. Если источник даёт только
  рейтинг без количества, `count` может отсутствовать.
- `attributes` — технические/дополнительные параметры как пары
  `name`/`value`/`unit`.
- Масса, объём и количество единиц в упаковке не смешиваются с ценой за
  единицу измерения.

## `price_observations`

Каждое наблюдение — отдельная запись:

```json
{
  "observation_id": "po_current",
  "price_role": "current",
  "value": "73.99",
  "currency": "RUB",
  "source_label": "Текущая цена",
  "source_context": {
    "page": "product_detail",
    "component": "main_price",
    "source_field": "price",
    "raw_text": "73,99 ₽"
  },
  "evidence_type": "api_field",
  "collected_at": "2026-12-08T10:00:00+00:00",
  "validity": null,
  "association_status": "not_applicable",
  "source_locator": { "kind": "api_field", "locator": "price" }
}
```

`price_role`:

| Роль | Смысл |
| :--- | :--- |
| `regular` | обычная цена |
| `current` | текущая цена |
| `promo` | акционная цена |
| `loyalty` | цена участника программы лояльности |
| `subscription` | цена по подписке |
| `special_condition` | цена по особому условию |
| `unit_price` | цена за единицу измерения; требует `unit` |
| `old_price` | старая/зачёркнутая цена |
| `bundle` | цена при покупке определённого количества; требует `bundle_quantity` |
| `unknown` | роль не определена |

Правила:

- `value` — **десятичная строка** без потери точности; `currency` — явная
  (сейчас `RUB`), не выводится из локали.
- `price_min` / `price_max` **не** становятся `current` автоматически.
  Диапазон хранится в retailer payload с `role: "unreconciled"`; среднее не
  вычисляется, диапазон не участвует в обычном reconciliation
  ([ADR-1](ADR-001-snapshots-v1.md#adr-1-price_min--price_max-x5-и-дикси)).
- Цена за килограмм и цена за упаковку — разные наблюдения.
- Базовая цена не заменяется детальной без отдельного правила reconciliation.

## `condition_evidence` и связь с ценой

```json
{
  "condition_id": "cond_loyalty",
  "condition_type": "loyalty_card",
  "text": "Цена по карте лояльности",
  "normalized": { "loyalty_program": "Клуб друзей", "discount_percent": "10" },
  "association_status": "linked",
  "linked_observation_ids": ["po_promo"],
  "evidence_type": "page_text",
  "collected_at": "2026-12-08T10:00:00+00:00",
  "source_locator": { "kind": "page_text", "locator": "promo block" }
}
```

- `linked` — источник явно подтверждает связь; цена обязана иметь
  `condition_ref`, а условие — `linked_observation_ids` с этой ценой.
- `unlinked` / `ambiguous` — связь не подтверждена; `linked_observation_ids`
  не заполняется, цена не получает `condition_ref`.
- Если условие есть в тексте, но связь неоднозначна, оно сохраняется
  отдельным evidence, а не приклеивается к цене.

## `availability`

`status`: `available`, `not_available`, `unknown`, `not_applicable`,
`not_extracted`, `error`. Дополнительно: `orderable`, `quantity`,
`quantity_unit`, `store_scope`, `source_status_text`.
`in_stock` из существующих выгрузок — это сигнал источника, а не гарантия
доступности во всех магазинах.

## `assets`

```json
{
  "state": "present",
  "primary_asset_id": "img_1",
  "images": [
    {
      "asset_id": "img_1",
      "url": "https://image.globus.ru/...",
      "role": "primary",
      "position": 1,
      "caption": "Основное изображение",
      "alt": "Название товара",
      "source_locator": { "kind": "dom_selector", "locator": "img[1]" }
    }
  ],
  "documents": []
}
```

Правила:

- `asset_id` уникален; `position` уникальна и возрастает.
- Ровно одно изображение с `role: "primary"`, его `position` = 1.
- `primary_asset_id` ссылается на это изображение.
- Порядок массива совпадает с порядком `position`.
- При `state != present` массив `images` пуст, `primary_asset_id`
  отсутствует.
- У каждого URL есть `source_locator`; домен проверяется по allowlist сети.

## `diagnostics`

```json
{
  "code": "PARTIAL_EXTRACTION",
  "severity": "warning",
  "message": "Composition and reviews were not extracted from the source.",
  "field": "$.product.composition",
  "source_locator": { "kind": "dom_selector", "locator": "product block" },
  "evidence_refs": []
}
```

`severity`: `info`, `warning`, `error`. Код — `^[A-Z][A-Z0-9_]{2,63}$`.

Правила статусов:

- `success` не может содержать `warning`/`error`; идентичность должна быть
  `verified` или `declared`; внешний ID обязателен.
- `partial` требует хотя бы один `warning`/`error`, внешний ID и разрешённую
  идентичность. Частичная карточка не выдаётся за полную.
- `identity_unresolved` требует `identity_status: "unresolved"` и `null`
  внешнего ID.
- Остальные статусы (`not_found`, `blocked`, `parse_error`, `unsupported`,
  `rate_limited`, `network_error`) требуют диагностику уровня
  `warning`/`error`.
- Отсутствие поля не трактуется как доказательство отсутствия
  характеристики.

Подробнее: [COLLECTION_STATUS.md](COLLECTION_STATUS.md).

## `evidence` и `integrity`

`evidence` — массив locators:

```json
{
  "evidence_id": "ev_price_current",
  "kind": "api_field",
  "locator": "price",
  "source_url": "https://online.globus.ru/products/...",
  "fetched_at": "2026-12-08T09:59:58+00:00",
  "raw_value": "73.99",
  "content_hash": "sha256:...",
  "extracted_value": "73.99"
}
```

`integrity`:

```json
{
  "hash_algorithm": "sha256",
  "canonicalization": "grocery-json-c14n-v1",
  "excluded_paths": ["$.integrity.snapshot_hash"],
  "snapshot_hash": "sha256:..."
}
```

`raw_evidence` в текущем v1 хранится **inline** в snapshot (с ограничением
размера). Внешнее файловое хранилище, дедупликация и retention/cleanup —
принятая политика [ADR-3](ADR-001-snapshots-v1.md#adr-3-хранение-raw-evidence-и-retention-policy),
но в текущей реализации их нет.

`snapshot_id` идентифицирует событие получения данных, а `snapshot_hash` —
содержимое. Это разные идентификаторы: `snapshot_id` — UUIDv4 (схема
проверяет формат, helper `new_snapshot_id()` возвращает новый UUID на каждую
попытку), `snapshot_hash` — `sha256:`-хеш канонического JSON. 64-символьный
sha256-литерал не проходит шаблон UUIDv4. Политика зафиксирована в
[ADR-6](ADR-001-snapshots-v1.md#adr-6-snapshots-для-blocked-и-not_found).

Исторические snapshots с не-UUID `snapshot_id` (например, `snap_...`) текущей
схемой **не принимаются** и не переписываются автоматически; для них нужен
миграционный проход или relaxed-reader. Это известное исключение
совместимости внутри v1, описанное в
[VERSIONING.md](VERSIONING.md#известное-исключение-совместимости-в-v1).

Хеш считается по каноническому JSON **без** самого поля
`$.integrity.snapshot_hash` — self-referential hash запрещён. Алгоритм и
правила описаны в [PROVENANCE_AND_HASHING.md](PROVENANCE_AND_HASHING.md).

## Полный минимальный пример

Валидный полный снимок:

[`tests/product_details/fixtures/valid/globus_full.json`](../../tests/product_details/fixtures/valid/globus_full.json)
