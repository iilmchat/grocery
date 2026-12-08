# Примеры снимков

Полные синтетические снимки для каждой из девяти сетей. Они не содержат
реальных персональных данных, cookies или токенов. Значения полей —
синтетические; фактические возможности источника описаны в
[`FIELD_MATRIX.md`](../../../../docs/product_details/FIELD_MATRIX.md).

| Сеть | Файл |
| :--- | :--- |
| Ашан | [`auchan_full.json`](auchan_full.json) |
| Чижик | [`chizhik_full.json`](chizhik_full.json) |
| Дикси | [`dixy_full.json`](dixy_full.json) |
| Глобус | [`globus_full.json`](globus_full.json) |
| Магнит | [`magnit_full.json`](magnit_full.json) |
| Перекрёсток | [`perekrestok_full.json`](perekrestok_full.json) |
| Пятёрочка | [`pyaterochka_full.json`](pyaterochka_full.json) |
| Твой дом | [`tvoydom_full.json`](tvoydom_full.json) |
| Верный | [`verny_full.json`](verny_full.json) |

Файлы сгенерированы из
[`tests/product_details/fixture_builder.py`](../../../../tests/product_details/fixture_builder.py)
и совпадают с `tests/product_details/fixtures/valid/<key>_full.json`.
`snapshot_id` — стабильный синтетический UUIDv4 (детерминированный от имени
fixture), чтобы регенерация не создавала diff-шум; реальные сборщики
используют `validators.product_details.new_snapshot_id()` и получают новый
случайный UUID на каждую попытку.

Дополнительные сценарии (partial, no_image, multiple_prices, promo_conditions,
missing_external_id, `blocked_access`, `dixy_declared`,
`dixy_recovered_from_url`, `dixy_unresolved`, range-варианты и др.) лежат в
`tests/product_details/fixtures/valid/`.

Проверка:

```bash
python -m validators.product_details contracts/product_details/v1/examples
```
