# check_perekrestok_data.py
import json
from collections import Counter

d = json.load(open("perekrestok_products.json", encoding="utf-8"))
print(f"товаров в файле: {len(d)}")
print("по дням:", Counter(x["scraped_at"][:10] for x in d).most_common())
priced = sum(1 for x in d if "price_min" in x)
print(f"с ценами: {priced} из {len(d)}")
