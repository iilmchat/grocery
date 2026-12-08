# Происхождение, raw evidence и хеширование

## Что фиксируется

| Уровень | Где | Что содержит |
| :--- | :--- | :--- |
| snapshot | корень | `snapshot_id`, `collected_at`, `retailer_key`, `integrity` |
| source | `source` | `source_url`, `fetched_at`, `access_mode`, `record_locator` |
| catalog | `source.catalog_reference` | catalog id/url, category path, `record_hash` |
| field | `source_locator` и `evidence_refs` | где именно взято значение |
| evidence | `evidence[]` | locator, raw value, extracted value, content hash |
| raw | `raw_evidence[]` | ограниченный сырой фрагмент и его SHA-256 |

Каждое существенное значение должно иметь `source_locator` или
`evidence_refs`. Для цен обязателен `source_locator` у наблюдения; для
identity — `identity_evidence`.

## `evidence[]`

```json
{
  "evidence_id": "ev_current_price",
  "kind": "api_field",
  "locator": "data.products.items[0].price",
  "source_url": "https://online.globus.ru/products/...",
  "fetched_at": "2026-12-08T09:59:58+00:00",
  "raw_value": "7399",
  "content_hash": "sha256:...",
  "extracted_value": "73.99",
  "note": "API price in kopecks"
}
```

- `raw_value` — оригинальное свидетельство (строка), не нормализованное
  значение. Нормализация не должна уничтожать возможность восстановить
  оригинал.
- `extracted_value` — извлечённое значение (если полезно).
- `content_hash` — SHA-256 от UTF-8 `raw_value`. Если `raw_value` меняется,
  хеш обязан измениться.
- `source_url` проверяется по allowlist доменов сети.

## `raw_evidence[]`

```json
{
  "evidence_id": "raw_1",
  "content_type": "application/json",
  "content": "{\"price\":7399}",
  "sha256": "sha256:...",
  "byte_length": 14,
  "truncated": false,
  "source_locator": { "kind": "api_field", "locator": "response excerpt" },
  "note": "Synthetic raw evidence excerpt; no cookies or headers."
}
```

Правила:

- Размер ограничен схемой (`content` до 500 000 символов); при обрезке
  `truncated: true`, хеш считается от **сохранённого** фрагмента.
- `byte_length` — длина сохранённого UTF-8 фрагмента.
- **Запрещено** сохранять cookies, `Authorization`, токены, пароли,
  `Set-Cookie`, персональные данные (телефон, e-mail) и другие секреты.
  Валидатор отклоняет secret-like ключи и значения (Bearer/private key).
- Заголовки запросов не сохраняются. Если нужен факт заголовка — сохраняется
  только его нормализованное безопасное значение, без секретов.
- `raw_evidence` не является заменой `source_url` и `record_locator`.

Текущий v1 хранит `raw_evidence` **inline** в snapshot. Отдельное файловое
хранилище, ссылка на файл, дедупликация по SHA-256, retention/cleanup и
dry-run — это принятая политика
[ADR-3](ADR-001-snapshots-v1.md#adr-3-хранение-raw-evidence-и-retention-policy),
но она **не реализована** в текущем контракте и коде. Нельзя считать
наличие `raw_evidence` в snapshot реализацией внешнего storage layer.

## Канонический JSON `grocery-json-c14n-v1`

Алгоритм (реализован в `validators/product_details.py`):

1. Взять JSON-значение snapshot.
2. Рекурсивно отсортировать ключи объектов по возрастанию (Unicode code
   point).
3. Сериализовать с разделителями `,` и `:` без пробелов.
4. Кодировать в UTF-8, `ensure_ascii=False`.
5. Не допускать `NaN`/`Infinity`.

Порядок ключей и форматирование файла на диске не влияют на хеш. Порядок
массивов **влияет** (порядок изображений, цен и evidence значим).

## `snapshot_hash` без self-reference

Поле `$.integrity.snapshot_hash` исключается из хешируемого объекта:

```text
hash_input = snapshot minus $.integrity.snapshot_hash
snapshot_hash = "sha256:" + sha256(canonical_json(hash_input))
```

`integrity.excluded_paths` обязан быть ровно
`["$.integrity.snapshot_hash"]`; попытка изменить список отклоняется схемой.

Пример проверки:

```bash
python -m validators.product_details path/to/snapshot.json
```

Валидатор пересчитывает хеш и сравнивает. Если данные изменились, а хеш — нет,
файл отклоняется (`SNAPSHOT_HASH`).

## `snapshot_id` ≠ `snapshot_hash`

`snapshot_id` — UUIDv4 события получения данных (ADR-6). Он генерируется
заново для каждой попытки, даже если содержимое snapshot идентично:
`validators.product_details.new_snapshot_id()` возвращает `uuid.uuid4()`.
Схема envelope проверяет канонический UUIDv4-формат, поэтому 64-символьный
sha256-литерал не может выступать в роли `snapshot_id`. Исторические
snapshots с не-UUID `snapshot_id` текущей схемой не принимаются; они не
переписываются автоматически (см.
[VERSIONING.md](VERSIONING.md#известное-исключение-совместимости-в-v1)).

`snapshot_hash` — детерминированный хеш содержимого. Одинаковые данные дают
одинаковый хеш; разные попытки — разные `snapshot_id`. Эти значения нельзя
подменять друг другом, и `snapshot_id` не участвует в вычислении хеша
(он входит в хешируемый объект как обычное поле, но не является его источником).

## Хеш исходной catalog-записи

`source.catalog_reference.record_hash` считается тем же каноническим
алгоритмом от `retailer_payload.source_record`:

```text
record_hash = "sha256:" + sha256(canonical_json(source_record))
```

Если оба поля присутствуют, валидатор пересчитывает и сравнивает
(`CATALOG_RECORD_HASH`). Если raw record не сохранялся, `record_hash` может
отсутствовать; это не ошибка, но и проверить запись тогда нельзя.

## Что не хранить

- cookies, `Set-Cookie`, `Authorization`, bearer/basic credentials;
- токены приложения (`delivery_token`, JWT), пароли, API keys;
- номера телефонов, e-mail, адреса доставки и другие персональные данные;
- полные заголовки запросов/ответов;
- содержимое капчи/челленджа с персональными данными.

Секреты не должны попадать ни в `source_record`, ни в `raw_evidence`, ни в
`evidence.raw_value`. Валидатор проверяет ключи и типовые значения, но
окончательная ответственность — на сборщике.

## Нормализация

`normalize_snapshot()`:

- сортирует ключи объектов;
- пересчитывает `integrity.snapshot_hash`;
- **не** меняет значения, не удаляет evidence, не преобразует ID и деньги.

Round-trip: `JSON → validate → normalize → JSON` не должен терять значимые
исходные свидетельства. Это проверяется тестами
`tests/product_details/test_roundtrip.py`.
