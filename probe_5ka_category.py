"""Диагностика одной категории Пятёрочки: пусто, капча или хаб с детьми.

Открывает страницу в persistent-профиле `profile_5ka`, ничего не сохраняет
в выгрузки. Нужен, чтобы честно закрыть спорную категорию
`/catalog/apteka-gorzdrav--251C45669/` (0 товаров).

Запуск:
    python probe_5ka_category.py
    python probe_5ka_category.py --url /catalog/<slug>--<hash>/ --visible
"""
import argparse
import asyncio

from camoufox.async_api import AsyncCamoufox

BASE = "https://5ka.ru"
DEFAULT_URL = "/catalog/apteka-gorzdrav--251C45669/"


async def main(url_path, visible=False):
    url = url_path if url_path.startswith("http") else BASE + url_path
    async with AsyncCamoufox(
        headless=not visible,
        persistent_context=True,
        user_data_dir="profile_5ka",
        i_know_what_im_doing=True,
    ) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        print(f"[url] {url}")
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
        content = (await page.content()).lower()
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
        print("[text]", text[:600].replace("\n", " | "))
        return 0 if cards or flags["honest_empty"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--visible", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.url, args.visible)))
