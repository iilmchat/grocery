# Формат выходных данных

Каждый сборщик пишет массив объектов в `*_products.json`:

```json
[
  { "retailer": "globus", "product_id": "...", "name": "...", "...": "..." },
  { "retailer": "globus", "product_id": "...", "name": "...", "...": "..." }
]
```

Все цены в готовых файлах — **рубли** (`float`, копейки отделены точкой).
В API Глобуса цены приходят в копейках; сборщик делит их на 100.
`scraped_at` — ISO-8601, UTC, например `2026-11-27T02:33:13.123456+00:00`.

## Общие поля

| Поле | Тип | Описание | Где есть |
| :--- | :--- | :--- | :--- |
| `retailer` | string | Идентификатор сети: `globus`, `auchan`, `chizhik`, `dixy`, `pyaterochka`, `perekrestok` | везде |
| `product_id` | string / int | `plu` у Чижика, артикул/ID у остальных; у Дикси — ID из URL (`tst…`/`ЦТ…`) | везде |
| `name` | string | Название товара | везде |
| `url` | string | Абсолютная ссылка на карточку | везде |
| `image_url` | string / null | Ссылка на изображение | везде |
| `category_path` | array[string] | Путь(category) — от сети до подкатегории | Chizhik, Globus, Auchan |
| `category_slug` | string | Слаг категории, откуда взят товар | Dixy, X5, Globus, Auchan |
| `price` | float / null | Текущая цена | Chizhik, Globus, Auchan |
| `price_min` | float / null | Меньшая из найденных цен (обычно акционная) | Dixy, X5, Globus, Auchan |
| `price_max` | float / null | Большая из найденных цен (обычно обычная) | Dixy, X5, Globus, Auchan |
| `scraped_at` | string | Время получения записи | везде |

## Поля по сетям

### Глобус (`globus_products.json`)

| Поле | Описание |
| :--- | :--- |
| `product_id` | ID вида `000000000000746791_ST` |
| `category_path` | Путь по дереву; если товар в нескольких категориях — пути дополняются |
| `category_id`, `category_slug` | Категория верхнего уровня, откуда товар впервые получен |
| `price` | Цена за единицу (`price` API / 100) |
| `order_price` | Цена за упаковку (`order_price` / 100); для весовых товаров отличается от `price` |
| `old_price` | Старая цена (`cost` / 100), если есть |
| `promo_price` | `price`, если `price_representation.style` начинается с `special` |
| `price_style` | `regular` / `special` / `special+regular_crossed` |
| `uom` | Единица цены (`1 кг`, `1 шт`) |
| `package_type` | `piece` / `weight` / `weight-by-piece` |
| `weight_text`, `basket_step`, `quantity_max` | Параметры весового товара |
| `in_stock` | `active` из API |
| `badges` | Массив кодов бейджей |

### Ашан (`auchan_products.json`)

| Поле | Описание |
| :--- | :--- |
| `product_id` | `productId` из API (int) |
| `category_path` | названия из `categoryCodes` (сеть → подкатегория) |
| `category_slug` | Код категории каталога (`bakaleya`, `superceny`, ...) |
| `price`, `old_price` | `price.value`, `oldPrice.value` |
| `discount_percent` | Процент скидки из API |
| `brand` | Название бренда |
| `uom` | `price.per` (`weight_kg`, `piece`, ...) |
| `rating`, `reviews` | Рейтинг и число отзывов |
| `in_stock` | `active` и не `stock.not_available` |
| `badges` | Массив текстов/кодов бейджей |

### Чижик (`chizhik_products.json`)

| Поле | Описание |
| :--- | :--- |
| `product_id` | `plu` |
| `store_id` | Магазин (`HBBN`) |
| `price`, `promo_price` | Обычная и акционная цена из `prices` |
| `in_stock`, `stock_limit` | Наличие и остаток |
| `uom`, `rating`, `rates_count` | Единица, рейтинг, число оценок |
| `max_qty_per_order`, `orange_loyalty_points`, `property_clarification` | Доп. поля API |

### Дикси (`dixy_products.json`)

Набор полей: `retailer`, `product_id`, `product_key`, `url`, `name`,
`image_url`, `category_slug`, `category_name`, `rating`, `badge`,
`price_min`, `price_max`, `price_old`, `scraped_at`.

| Поле | Описание |
| :--- | :--- |
| `product_id` | Внутренний ID товара. Обычно числовой (`2000538475`), у части строк — с префиксом `ЦТ` (`ЦТ0037142`) |
| `product_key` | Путь карточки (`/product/<slug>-<code>/`) |
| `url` | Абсолютная ссылка; оканчивается на `<slug>-<url_code>/` |
| `price_min` / `price_max` | Акционная и обычная цена из карточки |
| `price_old` | Зачёркнутая цена (`card__price-crossed`), если есть |
| `rating`, `badge` | Рейтинг («4.6») и бейдж («по акции») |
| `category_name` | Название секции с карточки |

**ID и URL.** Правило: `product_id` должен совпадать с `url_code` — кодом в
хвосте URL после последнего дефиса. Для Дикси допускается транслитерация
`ЦТ → TST`: в базе 172 строки хранят `ЦТ0037142`, а URL оканчивается на
`tst0037142`. После нормализации совпадают все **15 311 / 15 311 (100 %)**;
literal tail match — **14 986 / 15 311 (97,88 %)**.

- `url_code` — код из хвоста URL, например `tst0037142`;
- `internal_id` — числовой `data-id` со страницы товара (например, `224297`);
  это **не** `product_id` и не `sku`, а внутренний идентификатор карточки;
- `data_xml` — значение атрибута `data-xml` со страницы (обычно `ЦТ0037142`);

Поля `url_code`, `internal_id` и `data_xml` пишет HTTP-дозагрузчик
`dixy_details_http.py`; в строках, собранных старым браузерным
`dixy_details.py`, их может не быть.
- 153 пустых ID были детерминированно восстановлены из URL скриптом
  `dixy_backfill_ids.py` (`tst → ЦТ`), отчёт —
  `dixy_id_backfill_20261208.json`.

Аудит `audit_ids.py` дополнительно проверяет пустые ID, дубли,
несовпадения и неисправимые строки; отчёт —
[`reports/id_integrity_2026-12-08.md`](../reports/id_integrity_2026-12-08.md).
На 08.12.2026 пустых ID, дублей и неисправимых строк — **0**.

### Дикси — детали (`dixy_details.json`)

Отдельный массив, по одной записи на товар. Ключ — `product_id`; резюм
хранится в `dixy_details_done.json`. На 09.12.2026 собрано **3 533** записей
из 15 311; осталось 11 778.

| Поле | Описание |
| :--- | :--- |
| `retailer` | `dixy` |
| `product_id` | ID товара (совпадает с `dixy_products.json`) |
| `url` | Ссылка на карточку |
| `scraped_at` | Время получения детали |
| `name` | Название из JSON-LD `Product` |
| `description` | Описание (HTML-сущности раскрыты) |
| `brand` | Бренд |
| `sku` | `sku` из JSON-LD; может служить запасным ID |
| `price` | Цена из `offers.price` |
| `price_currency` | Валюта (`RUB`) |
| `breadcrumbs` | Массив крошек со страницы |
| `stores_count` | Число магазинов с товаром |
| `rating`, `reviews_count` | Рейтинг и число отзывов |

> Детали пишутся только для строк с `product_id` или `sku` и непустым
> именем. Строка без ID и без имени **не помечается done**, чтобы не
> создавать «тихие заглушки».

### Пятёрочка / Перекрёсток

Набор X5: `retailer`, `product_id`, `url`, `name`, `image_url`,
`category_slug`, `badge`, `scraped_at`, `price_min` / `price_max`.
`product_id` берётся из атрибута `data-qa="product-card-<id>"`;
в обеих базах на 08.12.2026 он заполнен у **100 %** строк и совпадает с
кодом в хвосте URL. Цены берутся из `meta[itemprop="price"]`, затем из
span-ов рублей/копеек, затем из текста рядом с `₽`.

- Пятёрочка: 10 380 товаров, 100 % с ценой.
- Перекрёсток: 68 958 товаров, 68 927 с ценой (99,96 %).

## Примеры

Глобус:

```json
{
  "retailer": "globus",
  "product_id": "000000000000746791_ST",
  "name": "Каша ржаная Yelli яблоко-корица 60г",
  "category_path": ["Акции", "Бакалея", "Здоровый выбор"],
  "category_slug": "akcii",
  "category_id": 20,
  "price": 73.99,
  "order_price": 73.99,
  "old_price": 99.99,
  "price_min": 73.99,
  "price_max": 99.99,
  "price_style": "special",
  "uom": "1 шт",
  "in_stock": true,
  "scraped_at": "2026-11-27T02:33:13.123456+00:00"
}
```

Ашан:

```json
{
  "retailer": "auchan",
  "product_id": 55839,
  "name": "Фейхоа, вес",
  "category_path": ["Овощи, фрукты, орехи", "Фрукты", "Экзотические"],
  "category_slug": "ovoschi-frukty-zelen-griby-yagody",
  "url": "https://www.auchan.ru/product/feyhoa_kg_ves/",
  "price": 249.99,
  "old_price": 449.99,
  "discount_percent": 44,
  "uom": "weight_kg",
  "in_stock": true,
  "scraped_at": "2026-11-27T03:56:47.654321+00:00"
}
```

> Поля `category_path` и `category_id` у Глобуса отражают **первую**
> категорию, в которой товар был встречен; при повторной встрече путь
> дополняется. Поэтому `category_slug` не всегда совпадает с первым
> элементом `category_path`.
