# `collection_status` и диагностика

## Статусы

| Статус | Когда использовать | Требования валидатора |
| :--- | :--- | :--- |
| `success` | карточка извлечена полноценно | нет `warning`/`error`; `identity_status` = `verified` или `declared`; внешний ID есть |
| `partial` | карточка есть, но часть полей не извлечена | минимум один `warning`/`error`; внешний ID есть; идентичность разрешена |
| `not_found` | карточка/товар не найден | минимум один `warning`/`error` |
| `identity_unresolved` | товар есть, но внешний ID не получен | `identity_status: "unresolved"`, внешний ID `null`, диагностика |
| `blocked` | капча, Qrator, жёсткий бан | диагностика |
| `parse_error` | страница открылась, но структура не разобрана | диагностика |
| `unsupported` | источник/формат не поддерживается контрактом | диагностика |
| `rate_limited` | 429/лимит запросов | диагностика |
| `network_error` | таймаут, DNS, обрыв | диагностика |

`success` и `partial` требуют непустое `product.name`. `partial` не должен
маскировать отсутствие ID: для этого есть `identity_unresolved`.

Для `blocked`, `not_found`, `parse_error`, `unsupported`, `rate_limited` и
`network_error` допустим `product: null`: snapshot описывает результат
попытки, а не фиктивную карточку. Валидатор требует диагностику, а
`blocked_access.json` фиксирует такой снимок без фиктивных цен, изображений и
идентификатора.

Политика [ADR-6](ADR-001-snapshots-v1.md#adr-6-snapshots-для-blocked-и-not_found)
требует нового случайного UUIDv4 на каждую попытку. Схема проверяет формат
UUIDv4; `validators.product_details.new_snapshot_id()` возвращает новый UUID
при каждом вызове, поэтому retry получает другой `snapshot_id` при том же
содержимом. Content hash (`integrity.snapshot_hash`) остаётся отдельным
полем. Исторические snapshots с не-UUID `snapshot_id` текущей схемой не
принимаются; см. [VERSIONING.md](VERSIONING.md#известное-исключение-совместимости-в-v1).

## Диагностика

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

- `code` — машиночитаемый, `^[A-Z][A-Z0-9_]{2,63}$`.
- `severity` — `info`, `warning`, `error`.
- `message` — человекочитаемое объяснение.
- `field` — JSONPath поля, если применимо.
- `source_locator` — где именно возникла проблема.
- `evidence_refs` — ссылки на `evidence`, если есть.

`info` не делает карточку частичной. `warning`/`error` при `success`
запрещены. `partial` без warning/error запрещён.

## Рекомендуемые коды

| Код | Уровень | Смысл |
| :--- | :--- | :--- |
| `PARTIAL_EXTRACTION` | warning | часть полей не извлечена |
| `IDENTITY_UNRESOLVED` | error | внешний ID отсутствует |
| `IDENTITY_CONFLICT` | error | несколько ID противоречат |
| `SOURCE_NOT_FOUND` | error | карточка/товар не найден |
| `ACCESS_BLOCKED` | error | капча/защита/бан |
| `PARSE_ERROR` | error | структура не разобрана |
| `UNSUPPORTED_FORMAT` | warning | формат источника не поддержан |
| `RATE_LIMITED` | warning | лимит запросов |
| `NETWORK_ERROR` | error | сетевой сбой |
| `MISSING_PRICE` | warning | цена не найдена, карточка частичная |
| `MISSING_IMAGE` | info | изображения нет; это не ошибка |
| `AMBIGUOUS_PROMO_LINK` | warning | условие акции не привязано к цене |
| `PRICE_RANGE_UNRECONCILED` | info | `price_min/max` сохранены как диапазон, не как текущая цена |
| `RAW_EVIDENCE_TRUNCATED` | info | raw evidence обрезан по лимиту |

Коды не являются закрытым enum в схеме: новые коды допустимы, если
соответствуют шаблону и описаны здесь.

## Состояния отсутствия vs статус сбора

Это разные вещи:

- `product.composition.state = "missing_in_source"` — источник не дал состав;
  карточка может быть `success`, если остальное полное.
- `collection_status = "partial"` — снимок в целом неполный; обязателен
  диагностический warning/error.
- `product.composition.state = "extraction_error"` — попытка была, но
  завершилась ошибкой; обычно это `partial`.
- `product.composition.state = "not_applicable"` — например, состав для
  электрического чайника; это не ошибка.

Нельзя писать `""` или `0` вместо отсутствующего значения и нельзя считать
отсутствие поля доказательством отсутствия характеристики.
