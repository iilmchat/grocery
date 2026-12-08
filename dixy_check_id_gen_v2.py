import json, re

rows = json.load(open("dixy_products.json", encoding="utf-8"))

def slug(url):
    return (url or "").rstrip("/").split("/")[-1]

def tail_code(url):
    m = re.search(r"-([0-9a-z]{5,})/?$", slug(url))
    return m.group(1).upper() if m else None

def prefix(c):
    m = re.match(r"^[A-Z]*", c or "")
    return m.group(0) if m else None

with_id = [r for r in rows if r.get("product_id")]
no_id   = [r for r in rows if not r.get("product_id")]

# --- ЭТАЛОН: строки с ID, у которых нецифровой хвост (те самые 302) ---
ref = [r for r in with_id if not re.search(r"-\d{6,}/?$", r["url"].rstrip("/"))]
n_exact = n_other = 0
safe_prefix = set()
for r in ref:
    c = tail_code(r["url"])
    if c and c == str(r["product_id"]).upper():
        n_exact += 1
        safe_prefix.add(prefix(c))
    else:
        n_other += 1
print(f"эталон: {len(ref)} строк | ID совпал с хвостом целиком: {n_exact} | по URL не восстановимо: {n_other}")
print("проверенные префиксы:", sorted(safe_prefix, key=len))
for r in ref[:6]:
    print("   ", str(r["product_id"]), " <- ", slug(r["url"])[-26:])

# --- БЭКФИЛЛ: только кандидаты, чей буквенный префикс подтверждён эталоном ---
by_pid = {str(r["product_id"]): r for r in with_id}
recovered = 0
for r in no_id:
    c = tail_code(r["url"])
    if not c or c in by_pid:
        continue
    if prefix(c) in safe_prefix:
        r["product_id"] = c
        by_pid[c] = r
        recovered += 1

if recovered:
    json.dump(rows, open("dixy_products.json.bak2", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(rows, open("dixy_products.json", "w", encoding="utf-8"), ensure_ascii=False)
left = sum(1 for r in rows if not r.get("product_id"))
print(f"бэкап: dixy_products.json.bak2 | восстановлено ещё: {recovered} | осталось без ID: {left}")
