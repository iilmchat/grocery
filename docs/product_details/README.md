# Product details snapshots — контракты Grocery v1

Единый версионируемый JSON-формат подробных карточек товаров для девяти сетей
Grocery. Контракт описывает **снимок** (snapshot), а не строку базы: он
сохраняет исходные цены, условия акций, доказательства происхождения и
retailer-specific поля, не подменяя отсутствующие данные догадками.

> Это отдельный слой. Он не меняет `*_products.json`, SQLite, каталоги,
> сопоставление товаров и не запускает сбор данных. Все примеры и тесты —
> синтетические, без обращения к сайтам и production-базам.

## Быстрый старт

```bash
# проверка одного снимка
python -m validators.product_details tests/product_details/fixtures/valid/globus_full.json

# проверка всех fixtures
python -m validators.product_details tests/product_details/fixtures/valid

# тесты
python -m pytest -q
```

## Структура

```
contracts/product_details/v1/
  envelope.schema.json       # уровень A: общий envelope
  common.schema.json         # общие $defs, переиспользуемые через $ref
  retailers/<key>.schema.json# уровень B: 9 сетевых payload
  registry.json              # канонические ключи, алиасы, домены, версия
validators/product_details.py# схема + семантическая проверка + хеши
validators/identifiers.py    # общий GTIN/GS1 Mod-10 модуль
tests/product_details/       # синтетические fixtures и тесты
docs/product_details/        # эта документация
```

## Документы

| Документ | Содержание |
| :--- | :--- |
| [ADR-001-snapshots-v1.md](ADR-001-snapshots-v1.md) | Принятые архитектурные решения v1, их классы и матрица фактической согласованности |
| [ENVELOPE.md](ENVELOPE.md) | Поля общего envelope, состояния, идентичность, цены, provenance |
| [FIELD_MATRIX.md](FIELD_MATRIX.md) | Фактические возможности девяти сетей: verified / partial / unsupported / unknown |
| [VERSIONING.md](VERSIONING.md) | Версионирование, совместимость, правила изменения |
| [COLLECTION_STATUS.md](COLLECTION_STATUS.md) | `collection_status`, диагностика, коды ошибок |
| [PROVENANCE_AND_HASHING.md](PROVENANCE_AND_HASHING.md) | evidence, raw evidence, канонический JSON и SHA-256 |
| [VALIDATION.md](VALIDATION.md) | Как работает валидатор и что именно отклоняется |
| [ADDING_A_RETAILER.md](ADDING_A_RETAILER.md) | Пошаговое добавление новой сети |
| [retailers/](retailers/) | По одному документу на сеть |

Архитектурные решения, включая `price_min`/`price_max`, идентификаторы Дикси,
raw evidence, единицы измерения, GTIN, `blocked`/`not_found`, `schema_version`,
область snapshot, будущий SQLite и баллы Чижика, зафиксированы в
[ADR-001-snapshots-v1.md](ADR-001-snapshots-v1.md). ADR не означает, что все
решения уже реализованы: фактический статус указан в его матрице
согласованности. На текущий момент ADR-1, ADR-2, ADR-5, ADR-6, ADR-7, ADR-8 и
ADR-10 согласованы (`consistent`), ADR-3 и ADR-4 остаются
`documentation_only`, ADR-9 — `not_applicable` для этого слоя.

## Канонические ключи

| Ключ Grocery | Файл выгрузки | Алиас | Примечание |
| :--- | :--- | :--- | :--- |
| `auchan` | `auchan_products.json` | — | API, Qrator |
| `chizhik` | `chizhik_products.json` | — | API, store `HBBN` |
| `dixy` | `dixy_products.json` | — | DOM + JSON-LD деталей |
| `globus` | `globus_products.json` | — | BFF API |
| `magnit` | `magnit_products.json` | — | Webgate API |
| `perekrestok` | `perekrestok_products.json` | — | DOM X5 |
| `pyaterochka` | `pyaterochka_products.json` | `5ka`, `x5` | канонический ключ проекта — `pyaterochka` |
| `tvoydom` | `tvoydom_products.json` | — | внутренний API |
| `verny` | `verno_products.json` | `verno` | внутри данных `retailer: "verny"` |

Алиасы **не принимаются молча**: валидатор требует канонический ключ.
`resolve_retailer_key("5ka", allow_alias=True)` — единственный явный способ
получить `pyaterochka`.

## Примеры

Полные синтетические примеры для каждой сети:

- `tests/product_details/fixtures/valid/<retailer>_full.json`
- сценарии: `partial`, `no_image`, `no_composition`, `no_current_price`,
  `multiple_prices`, `promo_conditions`, `gallery`, `missing_external_id`.

Пример Глобуса: [`tests/product_details/fixtures/valid/globus_full.json`](../../tests/product_details/fixtures/valid/globus_full.json).

## Границы

- Контракт не импортирует данные в БД и не меняет существующие каталоги.
- Не подтверждённые источником поля не заполняются: используется явное
  состояние (`missing_in_source`, `unknown`, `not_applicable`,
  `not_extracted`, `extraction_error`).
- `price_min` / `price_max` не считаются «текущей ценой»; диапазон хранится
  отдельно с `role: "unreconciled"`.
- Условие акции связывается с ценой только при `association_status: "linked"`
  и двусторонней ссылке; иначе это отдельное `unlinked`/`ambiguous` evidence.
- Интеграция с SQLite остаётся отложенным направлением
  ([ADR-9](ADR-001-snapshots-v1.md#adr-9-будущая-интеграция-с-sqlite)); в v1
  таблиц, миграций и адаптеров нет.
