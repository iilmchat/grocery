# clean_dixy_done.py
import json

stubs = json.load(open("dixy_stubs.json", encoding="utf-8"))
done = json.load(open("dixy_details_done.json", encoding="utf-8"))

stub_set = set(stubs)
kept = [i for i in done if i not in stub_set]
removed = len(done) - len(kept)

# бэкап исходного done на всякий случай
json.dump(done, open("dixy_details_done_backup.json", "w", encoding="utf-8"),
          ensure_ascii=False)

json.dump(kept, open("dixy_details_done.json", "w", encoding="utf-8"),
          ensure_ascii=False)

print(f"в done было:        {len(done)}")
print(f"убрано заглушек:    {removed}")
print(f"осталось в done:    {len(kept)}")
print("бэкап -> dixy_details_done_backup.json")
