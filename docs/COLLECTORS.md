# Сборщики по сетям

Здесь — подробности, которые не поместились в [README.md](../README.md).
Каждый раздел соответствует одному файлу в корне репозитория.

## Ашан — `auchan_collect.py`

**Тип:** API через браузерный контекст. **Результат:** `auchan_products.json`.

Почему браузер: сайт за Qrator, простой `urllib`/`requests` получает `401`
с крошечным телом. В Camoufox челлендж проходится автоматически, куки
сохраняются в persistent-профиле `profile_auchan/`.

- Страница каталога: `https://www.auchan.ru/catalog/` → 56 ссылок
  `/catalog/<code>/` (кеш `auchan_links.json`).
- API: `POST https://www.auchan.ru/v3/catalog/products/?orderField=rank&orderDirection=asc&merchantId=0&deliveryAddressSelected=0&perPage=100&page=N`
- Тело запроса:

  ```json
  {
    "filter": {
      "cashback_only": false,
      "active_only": true,
      "promo_only": false,
      "category": ["ovoschi-frukty-zelen-griby-yagody"]
    }
  }
  ```

- Ответ: `{"items": [...], "range": 1292, "activeRange": ..., "minPrice": ..., "maxPrice": ...}`.
  Количество страниц = `ceil(range / 100)`.
- Даже при `perPage=200` / `perPage=1000` API возвращает **100** товаров —
  это жёсткий лимит сервера.
- URL товара собирается как `https://www.auchan.ru/product/<code>/`.
- Категория `bezalkogolnoe-vino-i-pivo` ответила 404 и пропускается;
  вино всё равно присутствует через категорию «Алкоголь (самовывоз)».

Кеши: `auchan_links.json`, `auchan_done.json`, `profile_auchan/`.

## Глобус — `globus_collect.py`

**Тип:** чистый API, без браузера. **Результат:** `globus_products.json`.

- `GET https://online.globus.ru/catalog/` → из `__NEXT_DATA__` берём
  `runtimeConfig.browserAPIHost` и `props.pageProps.uuid`.
- Там же в `catalog-main` лежит дерево категорий; в сбор берётся только
  **верхний уровень** (29 узлов): проверено на «Мясе», что родитель содержит
  все товары подкатегорий.
- API: `POST {browserAPIHost}/api-web/v1/catalog:product-list`
  с телом `{url, category_id, sort, include: ["category","products"],
  pagination: {per_page, page}, is_tag, is_edlp}`.
- Заголовок `X-App-Id: <uuid>`; авторизация не нужна.
- `per_page` до **1000** — самый быстрый сборщик в репозитории.
- Цены приходят **в копейках**, делятся на 100. `price` — цена за единицу
  (≈ 1 шт или 1 кг), `order_price` — за упаковку, `cost` — старая цена.
- Сырые ответы первых страниц сохраняются в `globus_raw/<category_id>_p1.json`.

Кеши: `globus_links.json`, `globus_done.json`.

## Чижик — `chizhik_collect.py`

**Тип:** API через `page.evaluate(fetch)` в Camoufox. **Результат:** `chizhik_products.json`.

- Store: `HBBN`.
- Категории: `GET /catalog/v3/stores/HBBN/categories?mode=delivery&include_subcategories=1&include_restrict=true`.
- Товары: `GET /catalog/v2/stores/HBBN/categories/{cid}/overview?mode=delivery`.
- Если в родителе меньше товаров, чем `products_count`, отдельно дёргаются
  overview подкатегорий.
- Сырые overview сохраняются в `overviews/<cid>.json`.
- Ключ дедупликации — `plu`; если товар попал в несколько категорий,
  `category_path` дополняется.
- Кеша `*_done.json` нет: повторный прогон просто переписывает выгрузку.

## Дикси — товары, детали и ID

**Каталог:** [`dixy_collect.py`](../dixy_collect.py) (DOM + Camoufox) →
`dixy_products.json`. **Детали:** [`dixy_details.py`](../dixy_details.py) →
`dixy_details.json`.

### Каталог — `dixy_collect.py`

- Ссылки: `https://dixy.ru/catalog/` → все `a[href*="/catalog/"]`
  (кеш `dixy_links.json`).
- На странице категории нажимается «Показать ещё» или прокручивается лента,
  пока количество `article.card` перестанет расти.
- Из карточки берутся: `href`, `img`, название, рейтинг, бейдж,
  `data-section`, зачёркнутая и текущая цена. Цены пишутся в
  `price_min`/`price_max` (акционная/обычная) и отдельно в `price_old` —
  если в карточке есть и та, и другая (см. [DATA_SCHEMA.md](DATA_SCHEMA.md)).
- Чекпоинт каждые 5 категорий; резюм по `dixy_done.json` (по **ссылке**,
  не по slug: пары категорий вида `a_b` и `a/b` дают один slug).
- Цена парсится regex'ом с диапазоном 5…1 000 000 — «мусорные» числа
  (артикулы, рейтинги) в цены не попадают.

### ID-политика

На 08.12.2026 в `dixy_products.json` **15 311 строк, все 15 311 с
`product_id`**. Ранее пустые ID восстановлены детерминированно из URL:
`tst0037142 → ЦТ0037142` (скрипт
[`dixy_backfill_ids.py`](../dixy_backfill_ids.py), отчёт
`dixy_id_backfill_20261208.json`, всего **153 ID**). Бэкап перед записью
скрипт делает сам.

В базе живут оба написания: 172 строки имеют ID вида `ЦТ0037142`, а URL
оканчивается на `tst0037142`. Поэтому сверка допускает нормализацию
`ЦТ → TST`:

- literal tail match — **14 986 / 15 311 (97,88 %)**;
- нормализованный tail match — **15 311 / 15 311 (100 %)**;
- дублей и неисправимых ID — **0**.

Аудит выполняет [`audit_ids.py`](../audit_ids.py); он только читает данные
и пишет `reports/id_integrity_<дата>.md` плюс
`reports/id_integrity_latest.json`. Свежий отчёт —
[`reports/id_integrity_2026-12-08.md`](../reports/id_integrity_2026-12-08.md).

### Детали — `dixy_details.py`

- Идёт по `dixy_products.json`, открывает карточку и читает JSON-LD
  `Product`: `name`, `description`, `brand`, `sku`, `price`,
  `price_currency`.
- Дополнительно сохраняет `breadcrumbs`, `stores_count`, `rating`,
  `reviews_count`, `scraped_at`.
- Резюм — `dixy_details_done.json`; в done пишутся **оба ключа**: `product_id`
  и ключ URL (слаг для строк без ID). Это защищает от повторного обхода
  после бэкфилла ID.
- Строка без `product_id` и без `sku`, а также карточка без имени **не
  помечаются done** — иначе в базе появились бы «тихие заглушки».
- `recovered = {}` живёт **вне** `async with AsyncCamoufox`: ID, найденные на
  странице, не теряются при перезапуске сессии. В конце они вливаются в
  `dixy_products.json`.
- Верхний `KeyboardInterrupt` сохраняет состояние и выходит без трейсбека.

Состояние на 09.12.2026: **3 339 деталей из 15 311**, осталось **11 972**.

### HTTP-путь — `dixy_details_http.py`

- Докачивает только отсутствующие детали по обычному HTTP, без Camoufox;
  читает JSON-LD прямо из сырого HTML.
- Пишет чекпоинты атомарно, не помечает битые/несовпавшие строки как done,
  в конце вливает восстановленные `product_id` в `dixy_products.json`.
- В файл пишет только поля документированной схемы; `internal_id`,
  `data_xml`, `url_code`, `id_mismatch` остаются диагностикой прогона.
- 08.12.2026: прогон `--workers 2` (пауза 0,25–0,6 с) сохранил 24 детали и
  остановился на `HTTP 403`. 09.12.2026: одна проба дала `200`, затем
  `--workers 1 --pause-min 0.8 --pause-max 1.2` сохранил ещё 13 деталей
  и снова получил `403` через ~40 с. Вывод: плейн-HTTP упирается не в
  темп, а в квоту/репутацию IP или TLS-отпечаток; для остатка нужен
  Camoufox или API. Для диагностики есть `--limit N --dry-run`.
- Разведка API и замеры — [`reports/dixy_api_probe_2026-12-08.md`](../reports/dixy_api_probe_2026-12-08.md).

### Проба API — `dixy_api_probe.py`

- Делает ровно один запрос `quickSearch` по ещё не собранному SKU,
  ничего не пишет и не меняет данные.
- `200` + точный `xml_id` — API жив; `403` — канал закрыт, нужен
  кулдаун 2–3 часа; `--detail` добавляет второй запрос карточки.
- Только диагностика после блока, не массовый сбор.

### Защита каталога: Yandex SmartCaptcha

В браузере страница отдаёт 403 с заглушкой «Поставь галочку в поле „Я не
робот"». Headless-сборщик без детектора видит заглушку как «пусто»:
карточек 0, пауза, и категория повторяет `[0]` из прогона в прогон (на
27.11 — стабильный список: `skidki-po-karte_*` 14–18, `ovoshchi-frukty`,
`ovoshchi-frukty_frukty`, `voda-soki-napitki_lyubimye-napitki`,
`konditerskie-izdeliya-torty_lyubimye-sladosti`,
`ryba-moreprodukty-ikra_ikra`).

- **Не метить «пустые» категории в done без проверки** — «пусто» может
  быть маской капчи, и категория уйдёт из очереди навсегда без данных.
- Для диагностики: `dixy_probe.py` — открывает спорные ссылки из
  `dixy_links.json` в видимом окне Camoufox и печатает состояние страницы
  (капча / 404 / товары / честная пустота).
- За весь день 27.11.2026 headless-сборщик не поймал ни одной капчи,
  при этом Chrome с датацентровым VPN (Yandex Cloud) регулярно получал
  403. Защита Dixy сидит в первую очередь на репутации IP; прогоны
  с домашнего адреса — рабочий курс.
- Краш `Browser.close: Connection closed` на закрытии браузера — известный
  симптом Camoufox-разрыва; данные к этому моменту уже в чекпоинтах,
  прогон просто перезапускается резюмом.

Кеши: `dixy_links.json`, `dixy_done.json`, `dixy_details_done.json`.

## Пятёрочка — `pyaterochka_collect_v3.py`

**Тип:** DOM + Camoufox, persistent-профиль. **Результат:** `pyaterochka_products.json`.
`pyaterochka_collect_v2.py` оставлен как архив; канонический скрипт — **v3**.

- Ссылки: `https://5ka.ru/catalog/` → href с `--` (кеш `pyaterochka_links.json`).
- Профиль `profile_5ka`, `i_know_what_im_doing=True`, видимое окно
  (`headless=False`).
- **Прогрев перед обходом:** прогон открывает главную, ждёт 5–9 с,
  слегка скроллит — прежде чем лезть в категории.
- `scroll_collect()` опрашивает DOM с шагом 1 с (+ джиттер до 200 мс),
  ждёт появления новых карточек до `SCROLL_WAIT_SEC = 12` с; конец списка —
  нет новых карточек и высота не растёт; для «дёрганья» ленивой подгрузки
  делает толчок вверх/вниз.
- Цена: `meta[itemprop="price"]` (рубли с копейками), fallback — пары
  `[data-qa="price-tag-rubles"]` + `[data-qa="price-tag-pennies"]`, затем
  числа рядом с `₽`.
- Дополнительно: `pyaterochka_details.py` — сбор деталей карточек.

**Классификация состояний в v3 (`page_state`):**

| Состояние | Признак | Реакция |
| :--- | :--- | :--- |
| Норма | карточки есть | сбор категории |
| Капча | iframe/виджет challenge, `captcha` в title | человек решает в окне до 15 мин; затем пауза 3 мин и перезагрузка категории |
| Мягкий бан | «не смогли загрузить категории» | сохранить, закрыть сессию, пауза 10 мин, перезапуск |
| Жёсткий бан IP | «Проблемы со связью. Проверьте настройки интернета и VPN» | остановить прогон; паузы не помогают — смена IP и отдых 2–3 часа |
| Пустые категории | 0 карточек три раза подряд | сохранить, закрыть сессию, пауза 20 мин (`cold`) |
| Смерть браузера | `TargetClosedError` | состояние уже на диске, перезапуск через 90 с |

Если капча не решена за 15 минут, сессия закрывается и перезапускается —
`done` и товары к этому моменту уже сохранены.

**Механика капч (обкатано на живом прогоне 27.11.2026):**

- Челлендж приходит примерно раз в 5 категорий. В видимом окне капчу решает
  человек: скрипт ждёт до 15 минут, после решения — пауза 3 минуты и
  повторная загрузка категории.
- Каждая решённая капча оставляет куки клиренса в `profile_5ka` —
  последующие челленджи приходят реже.
- **Эскалация реальна:** после ~48 категорий непрерывного сбора X5 может
  поднять «жёсткую» капчу/блок, который паузы уже не отпускают. Рецепт —
  остановить прогон (Ctrl+C безопасен: товары и done пишутся после каждой
  категории) и дать IP/профилю остыть 1,5–2 часа. Затем `warmup_5ka.py`
  видимым окном → если каталог чистый → сборщик. Резюм продолжит с места
  остановки.
- Полезный флаг по ценам: категории, добавленные крупными пачками
  («новых N» ≫ «обновлено цен»), часто записаны без цены — ценники у 5ka
  рисуются лениво. Следующий прогон перезапишет цены.

**Состояние на 08.12.2026 16:54 MSK:** **10 380 товаров, 100 % с ценой**;
done = **124 / 125**. Не закрыта только
`/catalog/apteka-gorzdrav--251C45669/` — она отдаёт 0 товаров и остаётся
в очереди, чтобы не потерять её без проверки.

Кеши: `pyaterochka_links.json`, `pyaterochka_done.json`, `profile_5ka/`.

## Перекрёсток — `perekrestok_collect_v3.py`

**Тип:** DOM + Camoufox, persistent-профиль. **Результат:** `perekrestok_products.json`.
`perekrestok_collect_v2.py` и `perekrestok_collect_v3_0.py` оставлены как
архив; канонический скрипт — **v3**.

Логика сбора та же, что у Пятёрочки (chakra-разметка карточек,
`data-qa="product-card-*"` совместима с `scroll_collect`), но:

- база `https://www.perekrestok.ru`, ссылки вида
  `/catalog/<slug>--<хэш>` (кеш `perekrestok_links.json`, **156 ссылок**,
  из них реальных каталожных — **155**, одна внешняя ссылка Rustore);
- профиль задаётся переменной окружения `PK_PROFILE` (по умолчанию
  `profile_pk`);
- v3 держит один браузер на сессию, сохраняет состояние перед паузой и
  перезапускает сессию из `main()`, а не падает на закрытии браузера.

### Классификация состояний

| Состояние | Признак в v3 | Реакция |
| :--- | :--- | :--- |
| Норма | карточки есть | сбор категории, `cold_streak = 0` |
| Капча | iframe/виджет challenge, `captcha` в title | сохранить, закрыть браузер, пауза **10 мин** (`CAPTCHA_PAUSE_SEC = 600`), повторить; 5 капч подряд без успеха → `giveup` |
| Мягкий бан (`cold`) | 3 пустые категории подряд без капчи | сохранить, закрыть браузер, пауза по холодной шкале |
| Жёсткий бан IP | капча и пустые каталоги не отпускают после всех пауз; возможны 403 | явного детектора в v3 нет; лечится сменой IP/профиля и долгим отдыхом |
| Смерть браузера | `TargetClosedError` | состояние уже на диске, перезапуск сессии через **90 с** (`RESTART_PAUSE_SEC`) |

### Холодная шкала

Мягкий бан не лечится короткой паузой, поэтому в `main()` живёт сквозная
шкала:

- `COLD_BASE_SEC = 1200` (20 минут), `COLD_MAX_SEC = 7200` (120 минут);
- паузы **20 → 40 → 80 → 120 минут**, дальше потолок 120 минут;
- `cold_streak` увеличивается после каждой `cold`-сессии и **сбрасывается
  после любой успешной категории** (`empty_streak == 0`);
- шкала переживает перезапуски сессий, потому что считается в `main()`, а
  браузер к моменту паузы уже закрыт.

> **Исправленная ошибка:** раньше сообщение печатало «пауза 20 мин», но
> `main()` спал 90 секунд. Из-за этого холодная пауза фактически не
> наступала и прогон сделал 5 cold-циклов подряд. В v3 пауза считается по
> шкале и совпадает с сообщением.

**Важно про «пустые» done-категории:** 5 done-категорий с 0 новых товаров
— **не доказательство пустой страницы**. Товары могли быть собраны под
родительским хабом. Перед выводом «категория пустая» нужно сверяться с
родителем и логом.

**Состояние на 08.12.2026 16:54 MSK:**

- **68 958 товаров**, из них **68 927 с ценой (99,96 %)**;
- done = **155 / 156** ссылок; все **155** реальных каталожных ссылок
  закрыты;
- осталась 1 внешняя ссылка Rustore (0 товаров), это не категория;
- последний полный прогон — **08.12.2026 16:54**; прогон завершён штатно,
  пережил 2 перезапуска сессии (капча — пауза 10 минут, мягкий бан —
  холодная пауза 20 минут), жёсткого IP-блока не было.

Подготовка профиля: `warmup_pk.py` (для Пятёрочки — `warmup_5ka.py`).

**Фактика 27.11.2026:** первый прогон стартовал **сразу после «жёсткой»
капчи на Пятёрочке** — и прошёл категории без единого челленджа
(`novinki: пусто` — витрина-тег без собственной ленты, не блокировка).
Вывод: у X5 защита, вероятно, **по-доменная**, и репутация IP не
размазывается между 5ka.ru и perekrestok.ru. Тем не менее правило
**«один домен X5 за раз с одного IP»** оставляем: не давать холдингу
два сигнала одновременно.

Кеши: `perekrestok_links.json`, `perekrestok_done.json`, `profile_pk/`.

## Верный — `verno_collect.py` (API приложения)

Официальный сайт сети — `https://www.verno-info.ru/` (IP `185.191.32.15`,
доступен). Страница `/products` показывает только PDF-каталоги акций по
регионам (`/storage/catalogs/<region>/...pdf`) и не содержит товаров с
ценами. Адрес `verny.ru` (`31.177.76.145`) — не сайт сети: DNS резолвится,
но TCP/443 таймаутится — по этому симптому почти наверняка и проверялся
«недоступный» домен в старом прогоне.

Настоящий каталог обслуживает мобильное приложение `ru.vcr.verniy_all`:
его API-эндпоинты вытащены из APK, скачанного через публичный API RuStore
(`backapi.rustore.ru/applicationData/overallInfo/...` → `download-link`).

Авторизация (проверена 27.11.2026 на реальном номере):

1. `POST https://apptrade.ivoin.ru/api/v2/auth/send-sms` — телефон плюс
   четыре поля согласий (`agreement_user`, `agreement_user_date`,
   `agreement_adv`, `agreement_adv_date`); ответ `expires_in: 600`.
2. `POST .../v2/auth/verify-sms` с `phone` и `code` — временный токен
   `temp_…`, поле `is_registered: false`.
3. `POST .../v2/register` с `{token, phone, name, lastname, region}` —
   постоянный JWT и `delivery_token`. `region` — **не** 1, а ID из
   `GET .../v2/region-indices` (Москва = `3`).
4. `POST .../v2/devicekit` с JWT — регистрация устройства.

Каталог без цен доступен через `apptrade` по подписанным S3-ссылкам
(заголовок `Authorization: Bearer <JWT>`, `X-Region-City-Id: 3`):

| Эндпоинт | Что отдаёт |
| :--- | :--- |
| `GET .../v2/catalog/categories` | URL на JSON с 229 категориями |
| `GET .../v2/catalog/filters` | URL на JSON с 31 367 ID товаров (фacet'ы, без цен) |
| `POST .../v2/catalog/products/urls` с `{"uuids": [...]}` | URLs на JSON товаров по их ID: имя, картинка, описание, характеристики, но **без цен** |

Цены и остатки живут в API `https://app.verno-dostavka.ru/api3/`.
Аутентификация там — **query-параметр `delivery_token`** (не `Authorization`).
Каталожные эндпоинты сначала отвечают `400 «Не выбран магазин»`: магазин
фиксируется на сервере, когда пользователь выбирает его в приложении.
После выбора в приложении `GET /api3/catalog/categories-and-combos`,
`/api3/catalog/combos/`, `/api3/catalog/sliders/` и `/api4/sync/stocks`
начинают отдавать данные. Текущий `store_id` берётся из
`GET /api3/address/get-addresses`.

Цены отдаёт `apptrade`:
`GET .../v2/catalog/prices/<store_id>` (Bearer JWT) возвращает подписанную
ссылку на `price.ivoin.ru/mp/prices/<store_id>.json` с полями
`goods_id`, `price_for_unit`, `with_sale`, `price_for_quantum`.

Сборщик [`verno_collect.py`](../verno_collect.py) объединяет категории,
индекс товаров, карточки, цены и остатки в `verno_products.json`. Токены
создаёт [`verno_login.py`](../verno_login.py) и сохраняет в
`verno_auth.json` (в Git не попадает). Важно: повторный вход в приложении
инвалидирует предыдущий JWT — перед сбором нужно перелогиниться.

Алгоритм:

1. `GET .../v2/catalog/categories` → 229 категорий (построение `category_path`).
2. `GET .../v2/catalog/filters` → индекс из 31 367 товаров.
3. `GET .../v2/catalog/prices/<store_id>` → цены и скидки по магазину.
4. `GET https://app.verno-dostavka.ru/api4/sync/stocks?delivery_token=…`
   → остатки (`max_count`).
5. `POST .../v2/catalog/products/urls` батами по **100** UUID (лимит API)
   → подписанные ссылки на карточки; карточки кешируются в
   `verno_goods_cache.jsonl`.

В контрольном прогоне 27.11.2026: **4 466 товаров с ценами**, из них
3 725 в наличии, 182 категории. Цены привязаны к конкретному магазину —
товары без цены в нём в выгрузку не попадают.

Весовые товары (`unit = "г"`, `type = "weight"`) API отдаёт в рублях за грамм.
Сборщик пересчитывает их в рубли за килограмм (`× 1000`) и пишет
`uom = "кг"`; иначе цены вида `0.03 ₽` попадали в базу как есть. Контрольный
прогон 04.12.2026 после исправления: **4 531 товар, 4 320 с ценами**,
минимальная цена — `3.99 ₽`.

## Победа — разведка 27.11.2026, сборщик не добавлен

Сайт `https://магазинпобеда.рф/` — витрина с новостями и списком магазинов,
каталога цен там нет. Приложение `ru.tkleto.app.magazinpobeda` (Kotlin +
Ktor), APK скачан через публичный API RuStore (`appId 2063596798`).
OpenAPI-спецификации доступны по `/core/openapi.json` и `/openapi.json`.

| Назначение | Эндпоинт | Доступ |
| :--- | :--- | :--- |
| Каталог | `GET https://pobeda-magazin.siberian.pro/core/api/catalog/` | без токена отдаёт только 87 товаров; параметры `category_ids`, `shop_id`, `limit`, `offset`, `sort`, `search` |
| Категории | `GET .../core/api/categories/?parent_id=…` | 4 корня, подкатегории через `parent_id` |
| Магазины | `GET .../core/api/shops` | 791 магазин |
| Карточка | `GET .../core/api/catalog/{goods_id}`, `/ean/{ean}` | без токена |
| Фильтры | `GET .../core/api/catalog/filters?category_ids=…` | `401 Invalid authentication credentials` |
| Полная выгрузка | `GET .../core/api/catalog/sync?shop_id=…&updated_to=…&limit=…&after_id=…` | `401`, нужен JWT |
| OTP | `POST https://fastapi-app-prod.gulliver-ul.ru/auth/api/auth/otp/generate` | `{"phone": "+7…"}`, ответ `retryAfter` |
| Токены | `POST .../auth/api/auth/sms` | `{"phone", "code"}` → `access_token`, `refresh_token` |

Важно: префиксы разные — `core/api/…` и `auth/api/…` (не просто `/api/…`).
Анонимный каталог одинаков для всех магазинов: 25 случайных `shop_id`
дали те же 87 `goods_id`. Похоже, полный ассортимент открывается только
через `/catalog/sync` с JWT.

Проблема на текущий момент: после успешной отправки OTP хост
`fastapi-app-prod.gulliver-ul.ru` (`185.175.44.20:443`) перестал отвечать по
TCP, обменять код на токен не удалось. Хост
`pobeda-magazin.siberian.pro/auth/...` жив, но его БД не знает этот номер
(`user_not_found`). Дальше — повторить OTP, когда auth-хост поднимется,
и проверить `/catalog/sync`.

## Магнит — `magnit_collect.py` (webgate API сайта)

В отличие от предыдущих сетей, у Магнита есть полноценный интернет-магазин
`https://magnit.ru/` с ценами. Сайт на Nuxt; API вызывается без авторизации:

- `POST https://magnit.ru/webgate/v2/goods/search`
- заголовки: `X-Client-Name: magnit`, `X-Device-Platform: Web`,
  `X-App-Version: 2026.11.27-12.47`, `X-Platform-Version`, `X-Device-ID`,
  `X-Device-Tag: disabled`;
- тело: `{pagination:{limit:50,offset}, sort:{order:"desc",type:"popularity"},
  storeCode:"992301", storeType:"dostavka", catalogType:"2", term:"",
  categories:[id]}`.

Важно: `limit` больше 50 и `offset` больше ~10 000 дают 400 (`pagoffset`).
Поэтому сборщик разбивает каталог по **753 категориям** из
`/__sitemap__/catalog.xml` и в каждой идёт по `pagination.nextOffset`.
Поля `categories` должны быть целыми числами; `categoryIDs` игнорируется.
`storeCode` берётся из `window.__NUXT__.config` главной страницы
(по умолчанию Краснодар, `992301`), переопределяется `MAGNIT_STORE_CODE`.

Цены приходят **в копейках** (`price`, `promotion.oldPrice`), скидка — в
`promotion`. Ещё доступны `/webgate/v1/goods/filters` (фильтры/бренды),
`/webgate/v2/goods/multisearch`, `/webgate/catalog-bdui/v2/shelf`; картинки
раздаёт `images-foodtech.magnit.ru`.

Контрольный прогон 27.11.2026 для магазина `992301`: **21 126 товаров**,
все с ценами, без ошибок; 279 категорий с товарами (из 752 URL в sitemap).

## Твой дом — `tvoydom_collect.py` (внутренний API сайта)

Сайт `https://tvoydom.ru/` — интернет-гипермаркет. Каталог отдаёт внутренний
эндпоинт без авторизации:

- `POST https://tvoydom.ru/api/internal/catalog/<section_slug>` с телом
  `{"page": N, "pageSize": 100}` (заголовок `X-Requested-With: XMLHttpRequest`);
  без `pageSize` отдаётся только 15 карточек;
- ответ: `{total, filter, cards}`; 870 разделов берутся из
  `/sitemap-sections.xml`; карточки содержат `price`, `discountPrice`, `url`,
  `photo`, `sectionId`, остатки и характеристики.
- карточки кешируются в `tvoydom_cards_cache.jsonl`; `EXPORT_ONLY=1` строит
  выгрузку только из кеша, `START_INDEX`/`END_INDEX` позволяют дособрать хвост.

Мобильный API `https://tvoydom.ru/mobile/api/v1/catalog` требует валидную
версию клиента и отдаёт `449 «Необходимо обновить приложение»`, поэтому
используется именно внутренний API сайта. Контрольный прогон 27.11.2026:
**44 094 товара, все с ценами, 558 категорий**.

В карточке API `price` — обычная цена, `discountPrice` — акционная. В выгрузке
приводим к общей схеме: `price` — текущая, `old_price` — обычная (только при
скидке), `promo_price` — акционная, `regular_price` — обычная всегда.
Дополнительно сохраняются `brand`, `barcodes`, `uom`, `available_shops`.

Состояние на 04.12.2026: сайт переехал на новую витрину, старые
`/sitemap-sections.xml` и `/api/internal/catalog/<slug>` отдают **404**.
Свежий сбор поэтому недоступен; выгрузка и экспорт продолжают работать по
кешу (`EXPORT_ONLY=1`). Числовые `sectionId` остались от старого API, названия
разделов [`build_category_names.py`](../build_category_names.py) берёт из
JSON-LD `BreadcrumbList` карточки товара и сохраняет в
`category_names_tvoydom.json`. Названы 502 раздела из 558; удалённые
алкогольные разделы (2 266 товаров) подписаны вручную, 56 мелких разделов
(158 товаров) уходят в «Прочее». В экспорт попадают 28 верхнеуровневых
категорий вместо 558 числовых.

## О'КЕЙ — разведка 27.11.2026, сборщик не добавлен

- Сайт `https://www.okmarket.ru/` редиректит на `lenta.com/?web_platform=okey_web`
  и отдаёт **401** (видимо, гео/антибот).
- Приложение `ru.reksoft.okey` (RuStore `appId 2063694518`, версия 4.36.1).
  API-хост: `https://okeydostavka.ru`. Эндпоинты из APK:
  `store/{storeId}/catalog/categories`, `/primary`, `/search`, `/top`,
  `/product/{productId}`, `/product/prices`, `/promoproducts`, `/promos`.
- Прямые запросы к `/api/store/1/catalog/...` отвечают `200` с пустым телом —
  нужен корректный `storeId` и, вероятно, заголовки/сессия приложения.
  Полноценный источник цен пока не найден.

## Да! — разведка 27.11.2026, сборщик не добавлен

Официальный сайт `https://market-da.ru/` — новости, адреса магазинов и
промо-каталоги акций (PDF). Интернет-магазина и приложения с каталогом цен
не найдено; в RuStore приложение сети не обнаружено. Источника структурированных
цен нет.

## Вспомогательные скрипты

| Файл | Назначение |
| :--- | :--- |
| `smoke_env.py` | проверка Python и Camoufox |
| `fix_fpgen.py` | восстановление `values.dat` для Camoufox |
| `final_check.py` | сводка по всем локальным выгрузкам |
| `audit_ids.py` | сквозной аудит `product_id` и отчёт в `reports/` |
| `dixy_backfill_ids.py` | детерминированный бэкфилл ID Дикси из URL (`tst → ЦТ`) |
| `dixy_details_http.py` | резервная докачка деталей Дикси по HTTP (сейчас Qrator 403) |
| `make_export_5ka.py` | экспорт 5ka-подобных JSON в `exports/` |
| `compare_5ka.py`, `compare_details.py` | сравнение выгрузок с эталоном |
| `extract_next_data.py` | вытаскивание `__NEXT_DATA__` из сохранённого HTML |
| `recon_stores.py`, `recon2.py`, `probe_*.py`, `sniff_*.py` | разведка сайтов и API |
| `grocery/` | экспериментальный Scrapy-проект |
