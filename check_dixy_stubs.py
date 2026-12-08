# check_dixy_stubs.py
import json

details = json.load(open("dixy_details.json", encoding="utf-8"))

stubs = [d for d in details if not d.get("name")]
full = [d for d in details if d.get("name")]

print(f"всего записей:      {len(details)}")
print(f"полных записей:     {len(full)}")
print(f"заглушек (без name): {len(stubs)}")

ids = [d["product_id"] for d in stubs]
json.dump(ids, open("dixy_stubs.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("ID заглушек -> dixy_stubs.json")
