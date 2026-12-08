# Валидация контрактов

## CLI

```bash
python -m validators.product_details <file-or-dir> [<file-or-dir> ...]
python -m validators.product_details tests/product_details/fixtures/valid
python -m validators.product_details <file> --retailer globus
python -m validators.product_details <file> --no-hash
```

Коды возврата: `0` — все файлы валидны, `1` — есть ошибки. Ошибки печатаются
с путём (`$.product.composition`) и стадией (`SCHEMA`, `SEMANTIC`, `JSON`).

## Python API

```python
from validators.product_details import (
    load_and_validate,
    validate_snapshot,
    normalize_snapshot,
    seal_snapshot,
)

snapshot = load_and_validate("snapshot.json", retailer_key="globus")
normalized = normalize_snapshot(snapshot)
```

- `validate_snapshot(snapshot, retailer_key=None, verify_hash=True)` —
  возвращает snapshot без изменений или бросает `ContractValidationError`.
- `seal_snapshot(snapshot)` — записывает/пересчитывает `integrity`; полезно
  сборщикам после заполнения полей.
- `normalize_snapshot(snapshot)` — детерминированное представление без потери
  данных.

## Две стадии

### 1. JSON Schema (Draft 2020-12)

Проверяет:

- обязательные поля и точные типы;
- `retailer_key`, `schema_version`, `contract`; неизвестная версия
  отклоняется, поддержка нескольких MAJOR не реализована
  ([ADR-7](ADR-001-snapshots-v1.md#adr-7-политика-schema_version));
- enum статусов, ролей, состояний;
- структуру `retailer_payload` по выбранной сети;
- `additionalProperties: false` (неизвестные поля отклоняются);
- `format: date-time` с timezone;
- десятичные строки для денег (float не допускается);
- уникальность ссылок и массивов там, где это выразимо схемой.

Особый `TypeChecker` отклоняет `true`/`false` в позициях `integer`/`number`.
Это важно, потому что стандартный Python-валидатор обычно считает `bool`
подтипом `int`.

### 2. Семантические проверки

- канонические ключи сети и совпадение `retailer_key` в identity/source/payload;
- `collector_version` совпадает в корне и source;
- timezone-aware timestamps во всех известных местах;
- положительные денежные значения, диапазон, валюта и контекст валюты;
- `unit_price` требует `unit`, `bundle` — `bundle_quantity`;
- двусторонняя связь `price ↔ condition`; `linked` без ссылки запрещён;
- уникальность `observation_id`, `condition_id`, `asset_id`, позиций,
  URL изображений;
- ровно одно primary-изображение, position = 1, порядок по возрастанию;
- GTIN/EAN: длина 8/12/13/14, цифровой состав и контрольная цифра GS1 Mod-10
  для `identity.gtin` через общий модуль `validators/identifiers.py`; значение
  остаётся строкой и не приводится к `int`. `retailer_payload.barcodes` и
  `additional_ids` — непроверенные кандидаты, check digit для них намеренно не
  выполняется, автоматического объединения нет
  ([ADR-5](ADR-001-snapshots-v1.md#adr-5-gtinean-из-barcodes-и-других-источников));
- `schema_version`: SemVer-формат, поддержанный MAJOR и полная версия из
  `registry.json` (`SCHEMA_VERSION`);
- `price_range_as_collected`: `min <= max` при наличии обеих границ
  (`PRICE_RANGE_ORDER`); равные границы, одна граница и `null` допустимы;
- идентичность: `recovered_from_url` требует `url_path` evidence с совпадающим
  `observed_value` и не допускает восстановленный ID в
  `source_record.product_id`; `conflicted` требует ≥2 различных кандидатов
  (`IDENTITY_URL_EVIDENCE`, `IDENTITY_RECOVERY_MISMATCH`,
  `IDENTITY_RECOVERED_AS_DECLARED`, `IDENTITY_CONFLICT`);
- сохранение типа ID (`string` vs `integer`) и ведущих нулей;
- URL: только `https`, без credentials, host в allowlist сети;
- хеш `source_record` (если есть) и `snapshot_hash`;
- `evidence_refs`/`raw_evidence_refs` ссылаются на существующие записи;
- хеши evidence/raw evidence и длины;
- запрет secret-like ключей и значений;
- согласованность `collection_status` и `diagnostics`;
- `success`/`partial` не выдаются за полную карточку без ID/имени.

## Что именно отклоняется

Примеры из тестов:

| Сценарий | Стадия / код |
| :--- | :--- |
| неизвестная сеть | `SCHEMA` (`retailer_key`) |
| неверная/неподдержанная версия контракта | `SCHEMA` (`schema_version`) / `SCHEMA_VERSION` |
| `snapshot_id` не UUIDv4 | `SCHEMA` (`snapshot_id`) |
| обратный порядок границ диапазона | `PRICE_RANGE_ORDER` |
| восстановленный ID без `url_path` evidence | `IDENTITY_URL_EVIDENCE` |
| восстановленный ID как `product_id` | `IDENTITY_RECOVERED_AS_DECLARED` |
| `conflicted` без двух кандидатов | `IDENTITY_CONFLICT` |
| ID `string` при `id_value_type: integer` | `SCHEMA` / `IDENTITY_TYPE_MISMATCH` |
| `http://` или чужой домен | `SCHEMA` / `URL_DOMAIN` |
| `USD` вместо `RUB` | `SCHEMA` (`currency`) |
| отрицательная или `12,50` цена | `SCHEMA` (`value`) |
| timestamp без timezone | `SCHEMA` (`date-time`) |
| неоднозначная связь условия | `PRICE_CONDITION_BACKLINK` |
| дублирующийся `asset_id` | `ASSET_ID_DUPLICATE` |
| дублирующаяся позиция | `ASSET_POSITION_DUPLICATE` |
| чужое поле в payload | `SCHEMA` (`retailer_payload`) |
| `true` в integer-поле | `SCHEMA` (`integer`) |
| повреждённый JSON | `parse` |

Валидатор **не исправляет** данные: ни приводит типы, ни добавляет поля, ни
пересчитывает цены. Пересчёт хеша — отдельная явная операция `seal_snapshot`.

## Ограничения

- JSON Schema не умеет проверять бизнес-смысл «эта цена действительно
  текущая»; это делает семантика и источник.
- Allowlist доменов настраивается в `registry.json`; новый CDN нужно
  добавлять осознанно.
- Валидатор не ходит в сеть и не обращается к БД.
- Секрет-сканер — эвристика; он не заменяет дисциплину сборщика.
