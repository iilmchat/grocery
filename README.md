# grocery — сборщики товаров и цен сетей супермаркетов

**Набор автономных Python-парсеров для сбора каталогов и цен российских сетей супермаркетов.**

© 2026 RuChating (iilmchat) · grocery

---

## Что это

В репозитории лежит по одному самостоятельному скрипту на сеть: каждый собирает
товары, цены, изображения и категории и сохраняет результат в плоский
`*_products.json`. Общей библиотеки нет: скрипты копируют друг друга по
шаблону, чтобы их можно было запускать независимо и править точечно.

Есть два типа сборщиков:

- **API-сборщики** (`chizhik`, `globus`, `auchan`) — обращаются к внутренним
  API сайтов, быстрые и почти не нагружают страницы;
- **DOM-сборщики** (`dixy`, `pyaterochka`, `perekrestok`) — открывают страницы
  в Camoufox, прокручивают ленту до конца и читают карточки из HTML.

Цифры ниже — последние контрольные значения локальных выгрузок: для
Перекрёстка, Пятёрочки и Дикси — на **08.12.2026 16:54 MSK**, для остальных
сетей — на дату последнего прогона. Свежий снимок состояния и рисков — в
[`docs/STATUS.md`](docs/STATUS.md).

## Поддерживаемые сети

| Сеть | Скрипт | Метод | Контрольный объём | Статус |
| :--- | :--- | :--- | ---: | :---: |
| **Ашан** | [`auchan_collect.py`](auchan_collect.py) | API `/v3/catalog/products/` через Camoufox (Qrator) | **81 413** | ✅ |
| **Глобус** | [`globus_collect.py`](globus_collect.py) | BFF API `catalog:product-list`, без браузера | **48 158** | ✅ |
| **Дикси** | [`dixy_collect.py`](dixy_collect.py) | DOM + Camoufox, кнопка «Показать ещё» | **15 311** | 🟡 детали 3 339 / 15 311 |
| **Чижик** | [`chizhik_collect.py`](chizhik_collect.py) | API `/delivery/api`, store `HBBN` | 3 231 | ✅ |
| **Перекрёсток** | [`perekrestok_collect_v3.py`](perekrestok_collect_v3.py) | DOM + Camoufox, persistent-профиль, холодная шкала | **68 958** (68 927 с ценой) | ✅ 155 / 156 (1 внешняя ссылка) |
| **Пятёрочка** | [`pyaterochka_collect_v3.py`](pyaterochka_collect_v3.py) | DOM + Camoufox, persistent-профиль | **10 380** (100 % с ценой) | 🟡 124 / 125 |
| **Верный** | [`verno_collect.py`](verno_collect.py) | API приложения (JWT + `delivery_token`) | 4 320 в магазине | ✅ нужна SMS-авторизация |
| **Магнит** | [`magnit_collect.py`](magnit_collect.py) | Webgate API сайта `magnit.ru`, без авторизации | 21 126 | ✅ |
| **Твой дом** | [`tvoydom_collect.py`](tvoydom_collect.py) | внутренний API `tvoydom.ru/api/internal/catalog/` | 44 094 | ✅ |

> Статус 🟡 означает: сборщик рабочий, но полный прогон упирается в капчу,
> мягкий бан или незавершённую дозагрузку категорий. Для «полного» прогона
> используйте `*_done.json` как чекпоинт и перезапускайте скрипт — состояние
> переживает и капчу, и падение браузера.
>
> Детали Дикси лежат отдельно в `dixy_details.json`: собрано **3 339** из
> 15 311 товаров, осталось **11 972**. Плейн-HTTP исчерпан: даже 1 воркер
> с паузой 0,8–1,2 с блокируется после 13–24 запросов. Для остатка нужен
> браузерный [`dixy_details.py`](dixy_details.py) (Camoufox) или API-канал;
> [`dixy_details_http.py`](dixy_details_http.py) — только точечно.

У сборщиков есть `*_links.json` (список категорий) и `*_done.json`
(обработанные категории); у Дикси детали дополнительно копятся в
`dixy_details.json` с чекпоинтом `dixy_details_done.json`. Профили браузера
(`profile_*`) и сами выгрузки в Git **не коммитятся** — см.
[`.gitignore`](.gitignore).

---

## Документация

| Кому | Документ |
| :--- | :--- |
| Всем | [`docs/README.md`](docs/README.md) — хаб документации |
| Всем | [`docs/STATUS.md`](docs/STATUS.md) — снимок состояния на 08.12.2026 16:54 MSK |
| Пользователям | [`docs/COLLECTORS.md`](docs/COLLECTORS.md) — как запускать и что ждать от каждого сборщика |
| Разработчикам | [`docs/DATA_SCHEMA.md`](docs/DATA_SCHEMA.md) — формат выходных JSON |
| Интеграция | [`docs/INTEGRATION_CATALOG_DESK.md`](docs/INTEGRATION_CATALOG_DESK.md) — поставка в Catalog Desk |
| Контракты карточек | [`docs/product_details/README.md`](docs/product_details/README.md) — JSON snapshots v1 для 9 сетей |
| История версий | [`CHANGELOG.md`](CHANGELOG.md) |

---

## Требования

| Компонент | Версия |
| :--- | :--- |
| Python | **3.12+** (тестировалось на 3.12.10) |
| `camoufox` | 0.5.9+ (нужен DOM-сборщикам и Ашану) |
| `playwright` | 1.62+ (ставится зависимостью camoufox) |
| `scrapy` | 2.18+ (только для experimental-паука в `grocery/`) |
| Интернет | доступ к сайтам сетей; для Ашана — без блокировки Qrator |

Camoufox при первом запуске скачивает браузер (~200 МБ). Для API-сборщика
Глобуса браузер вообще не нужен.

### Установка

```bash
git clone https://github.com/iilmchat/grocery.git
cd grocery
pip install -r requirements.txt
python smoke_env.py            # проверка интерпретатора и Camoufox
```

Если Camoufox падает с `ValueError: Unable to create a ZSTDSeekContext`,
выполните один раз:

```bash
python fix_fpgen.py
```

Скрипт распаковывает повреждённый `fpgen/data/values.dat.zst` в обычный
`values.dat`, откуда fpgen читает данные без индекса.

---

## Быстрый старт

```bash
# Глобус — самый быстрый, без браузера (~30 секунд на категорию)
python globus_collect.py

# Ашан — через браузер с persistent-профилем profile_auchan
python auchan_collect.py

# Остальные сети
python chizhik_collect.py
python dixy_collect.py
python pyaterochka_collect_v3.py
python perekrestok_collect_v3.py

# Дикси: детали карточек (резюм по dixy_details_done.json)
python dixy_details.py
# резервный HTTP-вариант; запускать только после снятия блокировки Qrator
# python dixy_details_http.py

# Верный: один раз авторизоваться по SMS, затем собрать
python verno_login.py
python verno_collect.py

# Магнит — без авторизации
python magnit_collect.py

# Твой дом — внутренний API сайта, кеш в tvoydom_cards_cache.jsonl
python tvoydom_collect.py
```

Каждый сборщик можно прервать `Ctrl+C` и запустить заново — он продолжит
с того места, которое записано в `*_done.json`. Глобус и Ашан пишут товары
атомарно после **каждой** страницы, поэтому при падении теряется не более
одного запроса.

Проверить результат:

```bash
python final_check.py
```

Скрипт считает количество записей, уникальных `product_id`, пропуски цен,
картинок и URL по всем локальным выгрузкам.

---

## Как это работает

### API-сборщики

| Сеть | Endpoint | Пагинация |
| :--- | :--- | :--- |
| Чижик | `GET /catalog/v2/stores/HBBN/categories/{cid}/overview` | по подкатегориям |
| Глобус | `POST /d1-front-bff/api-web/v1/catalog:product-list` | `per_page` до 1000 |
| Ашан | `POST /v3/catalog/products/?...&perPage=100&page=N` | 100 товаров на страницу, всего в `range` |

Глобус читает `browserAPIHost` и `uuid` из `__NEXT_DATA__` страницы
`/catalog/`, после чего работает через `urllib`. Ашан недоступен для
`urllib` (401 от Qrator), поэтому запросы идут через `fetch()` из контекста
Camoufox с сохранением кук в `profile_auchan/`.

### DOM-сборщики

Открывают страницу категории, ждут отрисовки, собирают карточки
(`article` у Дикси, `[data-qa^="product-card-"]` у X5) и прокручивают до
упора. У Пятёрочки и Перекрёстка есть отдельные `warmup_5ka.py` /
`warmup_pk.py` для прогрева профиля перед сбором.

Канонические сборщики X5 — `pyaterochka_collect_v3.py` и
`perekrestok_collect_v3.py`. Они держат один браузер на сессию и умеют
переживать капчу и падение браузера без потери чекпоинта:

- **капча** — данные сохраняются, браузер закрывается, пауза, повтор;
- **мягкий бан** (пустые каталоги без капчи) — сессия закрывается, пауза по
  «холодной шкале»;
- **смерть браузера** (`TargetClosedError`) — состояние уже на диске,
  сессия перезапускается через 90 секунд.

У Перекрёстка холодная шкала — **20 → 40 → 80 → 120 минут**
(`COLD_BASE_SEC = 1200`, `COLD_MAX_SEC = 7200`): пауза считается в `main()`
и живёт сквозь перезапуски сессий, а после любой успешной категории
`cold_streak` сбрасывается. Профиль задаётся переменной окружения
`PK_PROFILE` (по умолчанию `profile_pk`).

### Формат результата

Общие поля: `retailer`, `product_id`, `name`, `category_path`,
`category_slug`, `url`, `image_url`, `price`, `scraped_at`. Подробности —
в [`docs/DATA_SCHEMA.md`](docs/DATA_SCHEMA.md).

Пример записи Глобуса:

```json
{
  "retailer": "globus",
  "product_id": "000000000000746791_ST",
  "name": "Каша ржаная Yelli яблоко-корица 60г",
  "category_path": ["Акции", "Бакалея", "Здоровый выбор"],
  "price": 73.99,
  "old_price": 99.99,
  "url": "https://online.globus.ru/products/kasha-rzhanaya-yelli-yabloko-koricza-60g-746791_ST/",
  "image_url": "https://image.globus.ru/mobile/57/97/4875797.jpg",
  "scraped_at": "2026-11-27T02:33:13.123456+00:00"
}
```

---

## Экспорт для эталонного формата 5ka

`make_export_5ka.py` превращает `pyaterochka_products.json` в набор файлов
`exports/5ka_<SAP>_<категория>_<время>.json.txt` схемы `schema_version: 1`:

```bash
python make_export_5ka.py
```

Поля `raw_text` в таком экспорте синтезируются из карточки, а не копируются
из DOM — это ограничение текущего сборщика.

---

## Экспорт в Catalog Desk

`export_catalog_desk.py` превращает локальные `*_products.json` в снимки
**Catalog Desk Export v2** (`collection_mode: api-snapshot`): цены приводятся
к общему виду «текущая / обычная / акционная», товары раскладываются по
верхнеуровневым категориям, рядом пишется `manifest.json` с SHA-256 файлов.

```bash
python export_catalog_desk.py
# → catalog_desk_out/<chain>/<категория>-<hash>.json + manifest.json

# сразу в приёмную папку Catalog Desk
python export_catalog_desk.py --out D:\Temp\catalog-desk\_incoming

# справочники категорий для сетей с числовыми ID (Магнит, Твой дом)
python build_category_names.py --chain magnit
python build_category_names.py --chain tvoydom
```

`build_category_names.py` создаёт `category_names_<chain>.json`; экспортёр
читает их автоматически и заменяет числовые ID на названия. Магнит: 278 ID
из 279 (устаревший `119555` → «Прочее»). Твой дом: 502 раздела из 558,
в категории хранится полный путь, в файлы товары раскладываются по 28
верхнеуровневым разделам. Без файлов экспорт работает по-старому.

Импорт на стороне Catalog Desk описан в
[`docs/INTEGRATION_CATALOG_DESK.md`](docs/INTEGRATION_CATALOG_DESK.md).
Контрольный прогон 04.12.2026: **267 468 товаров, 867 файлов** из 9 сетей;
импорт в схему `catalog-desk` проходит без ошибок (см. раздел документации).

---

## Диагностика и типичные проблемы

| Симптом | Причина | Лечение |
| :--- | :--- | :--- |
| `Unable to create a ZSTDSeekContext` | битый/неиндексированный `fpgen/data/values.dat.zst` | `python fix_fpgen.py` |
| `captcha` в HTML, 0 карточек | X5 поставила капчу на профиль | решить капчу в видимом окне; затем `warmup_5ka.py` / `warmup_pk.py`, повторить позже |
| «Проблемы со связью» у 5ka | жёсткий бан X5 по IP, паузы не помогают | остановить прогон, сменить IP и дать профилю остыть 2–3 часа |
| Перекрёсток: серия `[cold]` | мягкий бан без капчи (3 пустые категории подряд) | не трогать: шкала сама даёт 20 → 40 → 80 → 120 мин; после успешной категории счётчик сбрасывается |
| Категория помечена done, но «новых 0» | товары могли прийти под родительским хабом | не считать это доказательством пустой страницы; сверять с родителем |
| `dixy_details_http.py` получает 403 | Qrator блокирует HTTP после серии запросов | не запускать до снятия блока; использовать Camoufox-вариант `dixy_details.py` |
| Ашан отдаёт 401 | Qrator не пропустил новый профиль | удалить `profile_auchan/`, заново пройти челлендж в браузере |
| `PermissionError` при перезаписи JSON | другой процесс держит файл открытым | дождаться окончания второго прогона; в сборщиках есть ретрай |
| Сбор оборвался на середине | таймаут/падение сети | просто запустить скрипт ещё раз — продолжит с `*_done.json` |

Проверка окружения: `python smoke_env.py` (печатает интерпретатор и заголовок
тестовой страницы).

---

## Ограничения

- Цены зависят от выбранного магазина/адреса доставки и времени сбора —
  результаты следует считать снимком на момент `scraped_at`.
- Сборщики читают только публично доступные страницы; перед коммерческим
  использованием проверьте условия использования конкретного сайта.
- `Верный`: официальный сайт сети — `https://www.verno-info.ru/` (доступен),
  но это витрина с PDF-каталогами акций, а не каталог товаров с ценами.
  Товары и цены отдаёт API мобильного приложения
  `https://app.verno-dostavka.ru/api3/`, который требует токен, получаемый
  только после подтверждения телефона по SMS; токены создаёт
  `verno_login.py`. Цены привязаны к выбранному в приложении магазину —
  в контрольной выгрузке 4 320 товаров с ценами. Общий индекс каталога —
  31 367 товаров, но без цены в конкретном магазине они в выгрузку не попадают.
  Адрес `verny.ru`, фигурировавший в предыдущих выводах как «недоступный», к сети
  отношения не имеет (таймаут TCP). Подробности — в
  [`docs/COLLECTORS.md`](docs/COLLECTORS.md).
- `grocery/` — экспериментальный Scrapy-проект (пауки `chizhik`, `dixy`); основная
  разработка ведётся в standalone-скриптах в корне.
