# check_dixy_coverage.py
import json

base = json.load(open("dixy_products.json", encoding="utf-8"))
details = json.load(open("dixy_details.json", encoding="utf-8"))

have = {d["product_id"] for d in details if d.get("product_id")}
base_ids = [p.get("product_id") for p in base if p.get("product_id")]
missing = sorted(set(base_ids) - have)

print(f"строк в базе:      {len(base_ids)}")
print(f"уникальных ID:     {len(set(base_ids))}")
print(f"деталей собрано:   {len(have)}")
print(f"нет деталей:       {len(missing)}")

json.dump(missing, open("dixy_missing.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("список недостающих -> dixy_missing.json")
