"""Проверка: можно ли тянуть HTML товара Dixy через fetch() внутри страницы.

Если да — получаем cookies/clearance Qrator от браузера, но не рендерим
тяжёлые карточки: скорость выше в разы.
"""
import asyncio
import json
import time

from camoufox.async_api import AsyncCamoufox

URLS = [
    "https://dixy.ru/product/zefir-dolchemania-belo-rozovyy-300g-2000538475/",
    "https://dixy.ru/product/napitok-spirtnoy-oakheart-original-35-07-l-2000404598/",
]


async def main():
    t0 = time.time()
    async with AsyncCamoufox(headless=True, i_know_what_im_doing=True) as browser:
        page = await browser.new_page()
        print(f"[launch] {time.time() - t0:.1f}s", flush=True)

        t = time.time()
        resp = await page.goto("https://dixy.ru/", wait_until="domcontentloaded",
                               timeout=60000)
        print(f"[home] status={resp.status if resp else None} "
              f"{time.time() - t:.1f}s title={await page.title()!r}", flush=True)

        for url in URLS:
            t = time.time()
            result = await page.evaluate(
                """async (u) => {
                    const r = await fetch(u, {credentials: 'include',
                        headers: {'Accept': 'text/html,application/xhtml+xml'}});
                    const text = await r.text();
                    return {status: r.status, len: text.length,
                            hasLd: text.includes('application/ld+json'),
                            hasProduct: text.includes('"Product"'),
                            head: text.slice(0, 200)};
                }""", url)
            print(f"[fetch] {result['status']} len={result['len']} "
                  f"ld={result['hasLd']} product={result['hasProduct']} "
                  f"{time.time() - t:.1f}s", flush=True)
            print("        head:", result["head"].replace("\n", " ")[:150],
                  flush=True)

        t = time.time()
        try:
            await page.goto(URLS[0], wait_until="domcontentloaded", timeout=60000)
            print(f"[goto] {time.time() - t:.1f}s title={await page.title()!r}",
                  flush=True)
            n = await page.evaluate(
                "() => document.querySelectorAll('script[type=\"application/ld+json\"]').length")
            print(f"[goto] ld scripts: {n}", flush=True)
        except Exception as exc:
            print(f"[goto] {type(exc).__name__}: {str(exc)[:120]}", flush=True)


asyncio.run(main())
