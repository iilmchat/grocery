# clean_perekrestok_done.py
import json

done = json.load(open("perekrestok_done.json", encoding="utf-8"))

lost = [
    "/catalog/bezalkogolnye-napitki--268C46816",
    "/catalog/alkogolnye-napitki--268C46867",
    "/catalog/zdorovoe-pitanie--268C46903",
    "/catalog/dlya-mam-i-detey--268C46987",
    "/catalog/zootovary--268C47048",
    "/catalog/krasota-gigiena-apteka--268C47081",
    "/catalog/uborka--268C47153",
    "/catalog/dlya-doma-i-dachi--268C47195",
    "/catalog/sistemy-nagrevaniya--268C47271",
    "/catalog/vsya-gotovaya-eda--268C45694",
    "/catalog/kombo-po-novomu--268C59111",
    "/catalog/pravilnoe-pitanie--268C55951",
    "/catalog/zavtrak--268C45730",
    "/catalog/salaty-zakuski--268C45742",
]

# бэкап
json.dump(done, open("perekrestok_done_backup.json", "w", encoding="utf-8"),
          ensure_ascii=False)

kept = [c for c in done if c not in lost]
json.dump(kept, open("perekrestok_done.json", "w", encoding="utf-8"),
          ensure_ascii=False)

print(f"в done было: {len(done)}, убрано: {len(done) - len(kept)}, осталось: {len(kept)}")
