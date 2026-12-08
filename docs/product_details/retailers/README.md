# Retailer-specific contracts

| Сеть | Ключ | Документ | Схема |
| :--- | :--- | :--- | :--- |
| Ашан | `auchan` | [auchan.md](auchan.md) | `retailers/auchan.schema.json` |
| Чижик | `chizhik` | [chizhik.md](chizhik.md) | `retailers/chizhik.schema.json` |
| Дикси | `dixy` | [dixy.md](dixy.md) | `retailers/dixy.schema.json` |
| Глобус | `globus` | [globus.md](globus.md) | `retailers/globus.schema.json` |
| Магнит | `magnit` | [magnit.md](magnit.md) | `retailers/magnit.schema.json` |
| Перекрёсток | `perekrestok` | [perekrestok.md](perekrestok.md) | `retailers/perekrestok.schema.json` |
| Пятёрочка | `pyaterochka` | [pyaterochka.md](pyaterochka.md) | `retailers/pyaterochka.schema.json` |
| Твой дом | `tvoydom` | [tvoydom.md](tvoydom.md) | `retailers/tvoydom.schema.json` |
| Верный | `verny` | [verny.md](verny.md) | `retailers/verny.schema.json` |

Все схемы используют общие определения из `common.schema.json` через `$ref`
и подключаются к envelope по `retailer_key`.
