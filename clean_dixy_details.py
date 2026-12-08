# clean_dixy_details.py
import json

details = json.load(open("dixy_details.json", encoding="utf-8"))

full = [d for d in details if d.get("name")]
removed = len(details) - len(full)

# бэкап на всякий случай
json.dump(details, open("dixy_details_backup.json", "w", encoding="utf-8"),
          ensure_ascii=False)

json.dump(full, open("dixy_details.json", "w", encoding="utf-8"),
          ensure_ascii=False)
print(f"удалено заглушек: {removed}, осталось полных: {len(full)}")
print("бэкап исходника -> dixy_details_backup.json")
