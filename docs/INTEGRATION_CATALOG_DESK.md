# Поставка данных в Catalog Desk

`grocery` собирает каталоги и цены, `catalog-desk` (`D:\Temp\catalog-desk`) —
локальная аналитическая база. Связка сделана через файловый контракт
**Catalog Desk Export v2**: `grocery` пишет нормализованные JSON-снимки,
`catalog-desk` импортирует их своим штатным импортёром.

## 1. Что генерируется

```bash
python export_catalog_desk.py
```

Скрипт читает локальные `*_products.json` и раскладывает результат:

```text
catalog_desk_out/
  manifest.json
  auchan/   <категория>-<hash>.json
  globus/   ...
  dixy/     ...
  chizhik/  ...
  verny/    ...
  magnit/   ...
  tvoydom/  ...
  5ka/      ...
  perekrestok/ ...
```

- один файл — одна верхнеуровневая категория;
- `manifest.json` содержит количество товаров, файлов, пропусков и SHA-256
  каждого файла;
- `catalog_desk_out/` исключён из Git.

Полезные режимы:

```bash
# только две сети и сразу в приёмную папку Catalog Desk
python export_catalog_desk.py --chains magnit,tvoydom --out D:\Temp\catalog-desk\_incoming

# один файл на сеть (категория «каталог»)
python export_catalog_desk.py --single-file

# посчитать без записи
python export_catalog_desk.py --dry-run

# включить товары без цены (prices.current = null)
python export_catalog_desk.py --include-no-price
```

## 2. Контракт Export v2

```json
{
  "schema_version": 2,
  "chain": "magnit",
  "source": "magnit.ru-api-snapshot",
  "collection_mode": "api-snapshot",
  "captured_at": "2026-12-04T09:00:00+00:00",
  "source_url": "https://magnit.ru/",
  "category": "Икра",
  "store": {"sap_code": "992301", "name": "Магнит"},
  "products": [
    {
      "id": "1000362586",
      "name": "Икра лососевая ... 230 г",
      "prices": {"current": 79.0, "regular": 89.99, "discount": 79.0},
      "image_links": ["https://images-foodtech.magnit.ru/..."],
      "url": "https://magnit.ru/product/1000362586-...",
      "category": "Икра",
      "brand": "Русское море",
      "uom": "шт",
      "in_stock": true
    }
  ]
}
```

Импортёр `catalog-desk` читает такие файлы веткой
`row_from_api_product()`: `id` → PLU, `prices.current` → текущая цена,
`prices.regular` → обычная, `prices.discount` → акционная, `image_links` →
фото, `url` → карточка. `collection_mode = api-snapshot` явно отделяет
эти снимки от ручных DOM-выгрузок самого Catalog Desk.

## 3. Сети, SAP и правила цен

| `chain` | Источник grocery | SAP | Домен | Текущая цена |
| :--- | :--- | :--- | :--- | :--- |
| `auchan` | `auchan_products.json` | `ONLINE` | `www.auchan.ru` | `price` |
| `globus` | `globus_products.json` | `ONLINE` | `online.globus.ru` | `price` |
| `dixy` | `dixy_products.json` | `ONLINE` | `dixy.ru` | `price_min` |
| `chizhik` | `chizhik_products.json` | `HBBN` | `chizhik.club` | `promo_price` или `price` |
| `verny` | `verno_products.json` | `ONLINE` | `verno-dostavka.ru` | `price` |
| `magnit` | `magnit_products.json` | `992301` | `magnit.ru` | `price` |
| `tvoydom` | `tvoydom_products.json` | `ONLINE` | `tvoydom.ru` | `price` |
| `5ka` | `pyaterochka_products.json` | `35XY` | `5ka.ru` | `price_min` |
| `perekrestok` | `perekrestok_products.json` | `XSEO` | `www.perekrestok.ru` | `price_min` |

Обычная цена (`regular`) заполняется только если она больше текущей;
акционная (`discount`) — только при реальной скидке. Это защищает базу от
перевёрнутых пар «акция / обычная цена».

## 4. Приём в Catalog Desk

### 4.1. Зарегистрировать сети

В `catalog-desk/catalog_config.py` добавить записи в `STORES` (пример для
Магнита; остальные — по таблице выше):

```python
"magnit": {
    "title": "Магнит",
    "domain": "magnit.ru",
    "www_domain": "magnit.ru",
    "match_domains": ["magnit.ru", "www.magnit.ru"],
    "product_url_prefix": "https://magnit.ru/product/",
    "catalog_url_prefix": "https://magnit.ru/catalog/",
    "category_id_regex": r"/(\d+)/?$",
    "image_hosts": ["images-foodtech.magnit.ru"],
    "referer": "https://magnit.ru/",
    "source_markers": {"magnit.ru-api-snapshot"},
    "filename_prefix": "magnit",
    "sap_codes": ["992301"],
    "default_sap": "992301",
    "paths": {
        "exports": "magnit_exports",
        "categories": "magnit_category_lists",
        "details": "magnit_product_details",
        "photos": "photos_magnit",
    },
},
```

Для `5ka` и `perekrestok` достаточно добавить в `source_markers`
`5ka.ru-api-snapshot` и `perekrestok.ru-api-snapshot`.

### 4.2. Импортировать

```bash
# из папки grocery
python export_catalog_desk.py --out D:\Temp\catalog-desk\_incoming

# в catalog-desk
python import_5ka_catalog_v9.py --chain magnit --input-dir D:\Temp\catalog-desk\_incoming\magnit --no-photos
```

`--no-photos` обязателен для первого прогона: 260+ тысяч карточек, скачивание
всех изображений займёт часы и гигабайты. Фото остаются доступны по URL.

Импорт идемпотентен по SHA-256 файла: повторный запуск того же снимка
пропускается, новый снимок добавляет наблюдение в `price_history`.

### 4.3. Проверка

```bash
python - <<'PY'
import sqlite3
c = sqlite3.connect("pyaterochka_catalog_v9.sqlite3")
for row in c.execute("select chain, count(*) from products group by chain order by chain"):
    print(row)
print("history:", c.execute("select count(*) from price_history").fetchone()[0])
PY
```

Ожидаемый порядок: **~260 тыс. товаров** и столько же наблюдений цен на
первом полном прогоне (точное число зависит от текущих выгрузок).

## 5. Политика и происхождение

`catalog-desk` собирает свои данные только из DOM открытой страницы.
Снимки `grocery` получены API- и DOM-сборщиками вне Catalog Desk, поэтому:

- `collection_mode = api-snapshot` — не выдавать их за ручную DOM-выгрузку;
- `source = <домен>-api-snapshot` — видно происхождение;
- импортёр не делает сетевых запросов к магазинам, только читает файлы;
- при публикации отчётов указывать, что цены — снимок на `captured_at`
  для конкретного магазина/SAP.

## 6. Ограничения текущего снимка

- **Чижик**: 2 100 из 3 231 товаров без цены — пропускаются (в базе 1 131).
- **Дикси**: 180 товаров без цены (включая `0 ₽`) и 153 дубля PLU —
  пропускаются; импортируется 14 978.
- **Верный**: весовые товары пересчитаны из рублей за грамм в рубли за
  килограмм; 211 товаров без цены в магазине — пропускаются (4 320).
- **Глобус**: витрина «Акции» больше не считается верхнеуровневой
  категорией — товары раскладываются по реальным разделам.
- **Перекрёсток**: ~70 товаров без цены — пропускаются.
- **Магнит и Твой дом**: категории переводятся в названия справочниками
  `category_names_magnit.json` и `category_names_tvoydom.json`
  (`build_category_names.py`). У Магнита 279 ID схлопываются в 273 названия:
  шесть пар категорий называются одинаково. Один устаревший ID (`119555`,
  товар «Чистая линия») в справочнике отсутствует и попадает в «Прочее».
  У Твоего дома справочник хранит полный путь (`Продукты / Вино`), поэтому
  558 числовых разделов дают 28 верхнеуровневых файлов; в JSON товара
  сохраняется весь путь, файл и запись в базе получают верхний уровень.
  502 раздела названы автоматически, 9 удалённых алкогольных — вручную,
  56 мелких без карточек (158 товаров) — «Прочее».
- **Фото** не скачиваются, хранятся URL.
- Выгрузки пользователя (`perekrestok_products.json`, `pyaterochka_products.json`,
  `dixy_products.json`) могут обновляться параллельно — число товаров в
  `manifest.json` фиксирует момент экспорта.
