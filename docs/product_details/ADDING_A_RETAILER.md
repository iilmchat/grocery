# Как добавить новую торговую сеть

Добавление сети — изменение контракта, а не только сборщика. Порядок
обязателен: сначала фиксируются фактические поля и доказательства, потом
пишется схема.

## 1. Проверить фактический источник

- Открыть карточку товара и каталог.
- Зафиксировать: JSON API / DOM / JSON-LD / мобильный API.
- Проверить, какие поля **реально** приходят, а какие только кажутся
  доступными.
- Отдельно проверить:
  - тип внешнего ID (`string`/`integer`), ведущие нули, суффиксы;
  - GTIN/EAN и его check digit;
  - валюту и масштаб (рубли/копейки);
  - обычную/текущую/акционную/старую цену;
  - условия акции и связь с конкретной ценой;
  - единицы измерения и фасовку;
  - галерею и порядок изображений;
  - наличие/остаток и контекст магазина;
  - категории (строка/число/путь).

## 2. Выбрать канонический ключ

- Ключ — короткий `snake_case`, совпадает с `retailer` в выгрузках Grocery.
- Если исторический ключ отличается от ожидаемого (например, `5ka` →
  `pyaterochka`), добавить алиас в `registry.json`, но snapshot обязан
  содержать канонический ключ.
- Один и тот же ID в разных сетях — разные товары.

## 3. Создать retailer schema

Файл: `contracts/product_details/v1/retailers/<key>.schema.json`.

Минимально:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://grocery.local/contracts/product-details/v1/retailers/<key>.schema.json",
  "title": "<Retailer> retailer payload v1",
  "type": "object",
  "additionalProperties": false,
  "required": ["retailer_key", "source_price_mapping", "source_record"],
  "properties": {
    "retailer_key": { "const": "<key>" },
    "source_price_mapping": { "$ref": "../common.schema.json#/$defs/sourcePriceMapping" },
    "source_record": { "$ref": "../common.schema.json#/$defs/rawRecord" }
  }
}
```

Правила:

- Общие поля не дублировать: они уже в envelope/common.
- В payload — только то, что специфично для сети.
- `additionalProperties: false`: неизвестное поле должно отклоняться.
- Числовые ID, если источник отдаёт число, остаются `integer`; строковые —
  `string`. Не «унифицировать» типы.
- Деньги — десятичные строки, не float.
- Для диапазона `price_min/max` использовать `price_range_as_collected` с
  `role: "unreconciled"`, а не выдавать его за текущую цену.

## 4. Подключить схему

1. Добавить ключ в `registry.json`:
   - `canonical_retailer_keys`;
   - `retailer_contracts`;
   - `source_domains`.
2. Добавить `$ref`-ветку в `envelope.schema.json` (`allOf` → `if retailer_key`
   → `then retailer_payload`).
3. При необходимости добавить enum в `common.schema.json#/$defs/retailerKey`.
4. Синхронизировать `tests/product_details/fixture_builder.py`.

## 5. Добавить fixtures и тесты

- Полная карточка.
- Частичная карточка.
- Без изображения.
- Без состава.
- Без текущей цены.
- Несколько ценовых наблюдений.
- Промо-условия (linked и ambiguous).
- Галерея.
- Отсутствующий внешний ID с `identity_unresolved`.
- Негативные сценарии: неизвестная сеть, неверная версия, плохой ID/URL/
  валюта/цена, naive timestamp, дубли изображений, чужой payload,
  повреждённый JSON.

Тесты не должны обращаться к сети и production-базам.

## 6. Документация

- `docs/product_details/retailers/<key>.md`;
- строка в `FIELD_MATRIX.md` со статусами;
- ссылка на пример JSON;
- описание price mapping, категорий, галереи, доступности, ограничений.

## 7. Проверка

```bash
python -m pytest -q
python -m validators.product_details tests/product_details/fixtures/valid
```

## Чек-лист ревью

- [ ] ключ канонический, алиасы явные;
- [ ] ID не нормализован и не превращён в строку/число;
- [ ] `additionalProperties: false`;
- [ ] все деньги — строки, валюта явная;
- [ ] `price_min/max` не выдан за `current`;
- [ ] условия акций не приклеены без evidence;
- [ ] у изображений уникальные `asset_id` и `position`, одно primary;
- [ ] `source_locator`/`evidence` у существенных полей;
- [ ] единицы измерения не смешивают товар и основание цены
  ([ADR-4](ADR-001-snapshots-v1.md#adr-4-канонизация-единиц-измерения));
- [ ] GTIN-кандидаты не считаются валидными только из-за наличия `barcodes`;
  проверка должна идти через общий модуль, когда он появится (сейчас
  валидируется только `identity.gtin`)
  ([ADR-5](ADR-001-snapshots-v1.md#adr-5-gtinean-из-barcodes-и-других-источников));
- [ ] `snapshot_hash` пересчитан;
- [ ] нет cookies/токенов/персональных данных;
- [ ] обновлены fixtures, тесты, матрица и документ сети.

## Что нельзя делать

- менять SQLite/миграции в рамках добавления контракта;
- импортировать карточки в production-базу;
- менять существующий `v1` breaking-изменением;
- копировать реализацию Catalog Desk/S24 механически;
- заполнять отсутствующие поля догадками.
