import json, re

SRC = "dixy_products.json"
rows = json.load(open(SRC, encoding="utf-8"))

def url_pid(url):
    m = re.search(r"-(\d{6,})/?$", (url or "").rstrip("/"))
    return m.group(1) if m else None

with_id = [r for r in rows if r.get("product_id")]
no_id   = [r for r in rows if not r.get("product_id")]

# --- диагностика 302 расхождений ---
diff    = [r for r in with_id if url_pid(r["url"]) and str(r["product_id"]) != url_pid(r["url"])]
notail  = [r for r in with_id if not url_pid(r["url"])]
ok      = len(with_id) - len(diff) - len(notail)
print(f"с ID: {len(with_id)} | хвост совпал: {ok} | ID != хвосту: {len(diff)} | в URL нет цифрового хвоста: {len(notail)}")
for r in diff[:5]:
    print("  DIFF:", r["product_id"], "vs", url_pid(r["url"]), "|", r["url"][:80])
for r in notail[:5]:
    print("  NO-TAIL:", r["product_id"], "|", r["url"][:80])

# --- безопасный бэкфилл (только строки без ID) ---
by_pid = {str(r["product_id"]): r for r in with_id}
recovered = merged = skipped = 0

for r in no_id:
    pid = url_pid(r["url"])
    if not pid:
        skipped += 1
        continue
    if pid in by_pid:
        # это дубль существующего товара: доливаем пустые поля и выкидываем строку
        main = by_pid[pid]
        for k, v in r.items():
            if not main.get(k) and v:
                main[k] = v
        rows.remove(r)
        merged += 1
    else:
        # новый ID: с вероятностью ~96% это настоящий product_id.
        # Если нет — при переобходе details перезапишет его правильным из ld+json.
        r["product_id"] = pid
        by_pid[pid] = r
        recovered += 1

json.dump(rows, open(SRC + ".bak", "w", encoding="utf-8"), ensure_ascii=False)
json.dump(rows, open(SRC, "w", encoding="utf-8"), ensure_ascii=False)
print(f"бэкап: {SRC}.bak | восстановлено ID: {recovered} | слито с существующими: {merged} | без хвоста в URL: {skipped}")
print(f"итог: {len(with_id) + recovered} товаров с ID, в базе осталось {len(rows)} строк")
