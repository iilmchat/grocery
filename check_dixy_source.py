# check_dixy_source.py
import json
from collections import Counter

base = json.load(open("dixy_products.json", encoding="utf-8"))
print("строк в файле:     ", len(base))

ids = [p.get("product_id", "") for p in base]
print("строк без ID:      ", sum(1 for i in ids if not i))

c = Counter(i for i in ids if i)
dupes = {k: v for k, v in c.items() if v > 1}
print("уникальных ID:     ", len(c))
print("дублей сверх уник.:", sum(v - 1 for v in dupes.values()))
print("примеры дублей:    ", list(dupes.items())[:5])

done = json.load(open("dixy_details_done.json", encoding="utf-8"))
print("в done:", len(done),
      "| пересекается с базой:", sum(1 for d in done if d in c))
