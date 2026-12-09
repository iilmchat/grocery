"""Диагностика категорий Пятёрочки: пусто, капча, хаб или ошибка сайта.

Открывает страницы в persistent-профиле `profile_5ka`, ничего не сохраняет
в выгрузки. Нужен, чтобы честно закрыть спорную категорию
`/catalog/apteka-gorzdrav--251C45669/` (0 товаров), сравнив её с заведомо
непустой категорией.

Запуск:
    python probe_5ka_category.py
    python probe_5ka_category.py --url /catalog/<slug>--<hash>/ --visible
    python probe_5ka_category.py --url /a/ /b/ /c/
"""
import argparse
import asyncio

from camoufox.async_api import AsyncCamoufox

BASE = "https://5ka.ru"
DEFAULT_URLS = [
    "/catalog/apteka-gorzdrav--251C45669/",   # спорная, 0 товаров
    "/catalog/gotovaya-eda--251C12884/",      # контроль, заведомо непустая
]
ADDRESS_HINTS = ("addr", "store", "delivery", "city", "geo", "region")


async def probe(page, url_path):
    url = url_path if url_path.startswith("http") else BASE + url_path
    print(f"\n[url] {url}")
    resp = await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    print(f"[http] {resp.status if resp else '?'} -> {page.url}")
    await page.wait_for_timeout(8000)

    for attempt in range(1, 4):
        text_now = await page.evaluate(
            "() => (document.body.innerText || '')")
        cards_now = await page.evaluate(
            "() => document.querySelectorAll('[data-qa^=\"product-card-\"]').length")
        if cards_now or "что-то пошло не так" not in text_now.lower():
            break
        print(f"[retry {attempt}] страница отдала ошибку — жму «Повторить»")
        try:
            await page.get_by_text("Повторить", exact=True).first.click(timeout=5000)
        except Exception as exc:
            print(f"[retry {attempt}] кнопка не найдена: {type(exc).__name__}")
            break
        await page.wait_for_timeout(10000)

    for _ in range(3):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(2000)

    title = await page.title()
    text = await page.evaluate(
        "() => (document.body.innerText || '').slice(0, 2500)")
    cards = await page.evaluate(
        "() => document.querySelectorAll('[data-qa^=\"product-card-\"]').length")
    links = await page.evaluate(
        "() => [...document.querySelectorAll(\"a[href*='/catalog/']\")]"
        ".map(a => a.getAttribute('href')).filter((v, i, arr) => arr.indexOf(v) === i)")
    text_low = text.lower()

    print(f"[title] {title!r}")
    print(f"[cards] {cards}")
    print(f"[catalog_links] {len(links)}")
    for link in links[:20]:
        print(f"    {link}")
    print(f"[address_prompt] {'уточните адрес' in text_low}")
    print(f"[site_error] {'что-то пошло не так' in text_low}")

    flags = {
        "captcha": ("captcha" in title.lower() or "доступ ограничен" in text_low
                    or "подтвердите" in text_low or "я не робот" in text_low),
        "stub": "не смогли загрузить категории" in text_low,
        "blocked": "проблемы со связью" in text_low,
        "honest_empty": any(marker in text_low for marker in (
            "ничего не найдено", "нет товаров", "товары не найдены",
            "в этой категории пока нет")),
    }
    print("[flags]", flags)
    print("[text]", text[:400].replace("\n", " | "))

    resolved = bool(cards) or flags["honest_empty"]
    return resolved, flags, cards


async def main(url_paths, visible=False):
    async with AsyncCamoufox(
        headless=not visible,
        persistent_context=True,
        user_data_dir="profile_5ka",
        i_know_what_im_doing=True,
    ) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        failures = []

        def on_response(response):
            try:
                if response.status >= 400 and (
                        "5ka" in response.url or "/catalog" in response.url):
                    failures.append((response.status, response.url[:150]))
            except Exception:
                pass

        page.on("response", on_response)

        await page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(5000)

        local_keys = await page.evaluate("() => Object.keys(localStorage)")
        hints = [k for k in local_keys
                 if any(h in k.lower() for h in ADDRESS_HINTS)]
        print(f"[localStorage] keys={len(local_keys)} address_like={hints}")
        cookies = await context.cookies(BASE)
        cookie_hints = sorted({c["name"] for c in cookies
                               if any(h in c["name"].lower() for h in ADDRESS_HINTS)})
        print(f"[cookies] total={len(cookies)} address_like={cookie_hints}")

        results = {}
        for path in url_paths:
            resolved, flags, cards = await probe(page, path)
            results[path] = (resolved, flags, cards)

        if failures:
            print("\n[net_failures] последние ошибки:")
            for status, url in failures[-10:]:
                print(f"    {status} {url}")

        print("\n[summary]")
        all_ok = True
        for path, (resolved, flags, cards) in results.items():
            print(f"    {path}: resolved={resolved} cards={cards} flags={flags}")
            all_ok = all_ok and resolved
        return 0 if all_ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", nargs="*", default=DEFAULT_URLS)
    parser.add_argument("--visible", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.url, args.visible)))
