# Матрица фактических возможностей источников

Статусы описывают **текущие сборщики Grocery** и уже подтверждённые поля, а не
потенциал сайтов. `verified` не означает, что поле есть у каждого товара; это
означает, что источник и сборщик действительно дают его в основном потоке.

| Статус | Значение |
| :--- | :--- |
| `verified` | поле получено из источника и сохраняется в текущей выгрузке |
| `partial` | поле есть частично: производное, не для всех товаров, только в detail-сборщике или требует справочника |
| `unsupported` | поле не собирается и не подтверждено текущей реализацией |
| `unknown` | поле может быть доступно, но в Grocery это не проверено |

## Идентичность и контекст

| Поле | globus | auchan | chizhik | dixy | perekrestok | pyaterochka | magnit | tvoydom | verny |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `external_product_id` | verified | verified | verified | partial | verified | verified | verified | verified | verified |
| store / region | unknown | partial | verified | partial | unknown | partial | verified | partial | verified |
| category path | verified | verified | partial | partial | partial | partial | partial | partial | verified |
| source catalog reference | partial | partial | partial | partial | partial | partial | partial | partial | partial |

Примечания:

- `dixy`: в `dixy_products.json` часть строк исторически без `product_id`;
  детали восстанавливают ID из JSON-LD/SKU. Поэтому идентичность `partial`,
  а не `verified` для всей выгрузки. Если источник не объявил `product_id`,
  статус `recovered_from_url` означает, что ID восстановлен из URL-слага по
  утверждённому правилу; такой ID не выдаётся за исходный `product_id`
  ([ADR-2](ADR-001-snapshots-v1.md#adr-2-идентификаторы-старых-товаров-дикси-без-product_id)).
- `pyaterochka` / `perekrestok`: контекст магазина в товарной строке не
  сохраняется; SAP (`35XY`) известен на уровне выгрузки, не товара.
- `tvoydom`: `availableShops` — количество магазинов, не выбранный магазин.
- `chizhik`: магазин `HBBN` фиксирован.
- `magnit`: `store_code` (например, `992301`) сохраняется.
- `verny`: `store_id` приходит из приложения/адреса.

## Контент карточки

| Поле | globus | auchan | chizhik | dixy | perekrestok | pyaterochka | magnit | tvoydom | verny |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| name | verified | verified | verified | verified | verified | verified | verified | verified | verified |
| brand | unknown | verified | unknown | verified | unknown | unknown | unknown | verified | unknown |
| description | unknown | unknown | unknown | verified | unknown | partial | unknown | unknown | unknown |
| composition / ingredients | unknown | unknown | unknown | unsupported | unknown | partial | unknown | unsupported | unknown |
| nutrition | unknown | unknown | unknown | unsupported | unknown | partial | unknown | unsupported | unknown |
| allergens | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported |
| attributes / technical | unknown | unknown | unknown | unknown | unknown | partial | unknown | unknown | unknown |
| packaging / net content | verified | partial | partial | partial | partial | partial | partial | partial | partial |
| images / gallery | partial | partial | partial | partial | partial | partial | partial | partial | partial |
| rating / reviews | unsupported | verified | verified | partial | unsupported | unsupported | partial | partial | unsupported |
| availability / stock | verified | verified | verified | partial | unknown | unknown | verified | verified | verified |
| GTIN / EAN | unknown | unknown | unknown | unsupported | unknown | unknown | unknown | partial | unknown |
| manufacturer code | unknown | unknown | unknown | unknown | unknown | unknown | unknown | partial | partial |

Примечания:

- `dixy` description/brand/rating берутся из `dixy_details.py` (JSON-LD); это
  detail-слой, покрытие 3 302 из 15 311 на дату обследования.
- `pyaterochka` composition/nutrition/attributes/description — парсинг текста
  страницы деталей (`pyaterochka_details.py`), а не структурированный API;
  `description` в detail-записи намеренно `null`, текст лежит в `details_text`.
- `tvoydom` — непродовольственная сеть: состав/КБЖУ/аллергены для многих
  товаров не применимы. `barcodes` содержит несколько значений, но наличие
  поля **не доказывает** проверку GTIN. Общий модуль
  [`validators/identifiers.py`](../../validators/identifiers.py) проверяет
  длину, цифровой состав и контрольную цифру только для `identity.gtin`;
  `retailer_payload.barcodes` и `identity.additional_ids` остаются
  непроверенными кандидатами и не объединяются автоматически
  ([ADR-5](ADR-001-snapshots-v1.md#adr-5-gtinean-из-barcodes-и-других-источников)).
  Поэтому статус GTIN у Твоего дома — `partial`, а не `verified`.
- `verny` `item_code` — код товара приложения, не универсальный GTIN.
- `magnit` `gallery` присутствует в ответе API, но текущий сборщик берёт
  только первое изображение; поэтому `partial`.
- У X5 (`perekrestok`, `pyaterochka`) в каталоге есть только основное
  изображение; галерея появляется лишь в detail-сборщике Пятёрочки.

## Цены и условия

| Поле | globus | auchan | chizhik | dixy | perekrestok | pyaterochka | magnit | tvoydom | verny |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| regular / current / old | verified | verified | verified | partial | partial | partial | verified | verified | verified |
| promo price | verified | verified | verified | partial | partial | partial | verified | verified | partial |
| loyalty price | unsupported | unsupported | unsupported | unsupported | unknown | unknown | unsupported | unsupported | unsupported |
| subscription price | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported |
| unit price | partial | partial | partial | unsupported | unsupported | unsupported | unsupported | partial | partial |
| bundle / quantity price | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported | unsupported |
| promo conditions / mechanics | unknown | unknown | partial | unknown | unknown | unknown | partial | partial | unknown |
| price range as collected | — | `price_min/max` | — | `price_min/max`, `price_old` | `price_min/max` | `price_min/max` | — | — | — |

Примечания:

- `dixy`, `perekrestok`, `pyaterochka`: `price_min`/`price_max` **не**
  становятся `current`/`regular` автоматически. В retailer payload диапазон
  хранится как `price_range_as_collected` с `role: "unreconciled"`. Если
  источник не подтверждает роль цены, в снимке может не быть
  `price_observations`; для `dixy` detail-слой даёт явный `offers.price`
  из JSON-LD. Это правило зафиксировано в
  [ADR-1](ADR-001-snapshots-v1.md#adr-1-price_min--price_max-x5-и-дикси).
- `chizhik`: `labels`/`uom`/`orange_loyalty_points` есть, но **цены по
  карте** как отдельного денежного значения нет; баллы не являются ценой
  ([ADR-10](ADR-001-snapshots-v1.md#adr-10-orange_loyalty_points-чижика)).
- `magnit`: `promotion.oldPrice` даёт старую цену; условие акции как текст
  не подтверждено.
- `tvoydom`: `discountPrice` даёт промо, `price` — обычную; collector
  нормализует пару.
- `verny`: весовые товары приходят в рублях за грамм и пересчитываются в
  рубли за килограмм; это фиксируется в `normalization`.
- `globus`: `price` — цена за единицу, `order_price` — за упаковку; это не
  одно и то же наблюдение.

## Что не подтверждено

Следующие поля пока **не** следует заполнять из существующих выгрузок без
отдельного решения и проверки источника:

- состав, КБЖУ и аллергены для всех сетей, кроме подтверждённых detail-путей;
- бренд для сетей, где он не выделен отдельным полем;
- рейтинг и количество отзывов для Глобуса, Перекрёстка, Пятёрочки, Верного;
- цена по карте лояльности как денежное значение;
- цена по подписке;
- цена при покупке N единиц;
- структурированные промо-условия (сроки, пороги, механика) для большинства
  сетей;
- GTIN/EAN для всех сетей, кроме `tvoydom` (и то — только `identity.gtin`
  после проверки общим модулем; `barcodes` остаются кандидатами);
- точный магазин/регион для сетей, где сохраняется только онлайн-контекст.

## Как обновлять матрицу

1. Проверить фактический ответ API/DOM, а не только название поля.
2. Добавить/изменить поле в соответствующей retailer schema.
3. Добавить synthetic fixture и тест.
4. Обновить эту таблицу и документ сети.
5. Не менять статус `unknown` на `verified` без теста и evidence locator.
