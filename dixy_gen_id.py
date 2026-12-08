import json, re

SRC = "dixy_products.json"
rows = json.load(open(SRC, encoding="utf-8"))

def url_pid(url):
    m = re.search(r"-(\d{6,})/?$", (url or "").rstrip("/"))
    return m.group(1) if m else None

with_id = [r for r in rows if r.get("product_id")]
no_id   = [r for r in rows if not r.get("product_id")]

# проверка гипотезы: product_id == хвост URL
match = sum(1 for r in with_id if str(r["product_id"]) == url_pid(r["url"]))
print(f"с ID: {len(with_id)}, совпадает с хвостом URL: {match}")
if match / len(with_id) < 0.99:
    print("ГИПОТЕЗА НЕ ПОДТВЕРДИЛАСЬ — базу не трогаю")
    raise SystemExit

by_pid = {str(r["product_id"]): r for r in with_id}
recovered, skipped, merged = 0, 0, 0
for r in no_id:
    pid = url_pid(r["url"])
    if not pid:
        skipped += 1
        continue
    if pid in by_pid:
        merged += 1
        continue
    r["product_id"] = pid
    by_pid[pid] = r
    recovered += 1

json.dump(rows, open(SRC + ".bak", "w", encoding="utf-8"), ensure_ascii=False)
json.dump(rows, open(SRC, "w", encoding="utf-8"), ensure_ascii=False)
print(f"бэкап: {SRC}.bak | восстановлено {recovered}, без ID в URL: {skipped}, "
      f"слилось с существующими: {merged}")
