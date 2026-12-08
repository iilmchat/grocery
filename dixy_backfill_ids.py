"""Детерминированный бэкфилл product_id для строк Dixy без ID.

Основание: у 172 строк уже есть ID вида ЦТ0037142, а URL оканчивается на
tst0037142. Цифровая часть совпадает 172/172. Для оставшихся 153 строк
ID восстанавливается из URL по тому же правилу tst -> ЦТ.
Скрипт делает бэкап и атомарную запись, страницы не запрашивает.
"""
import json
import os
import re
import shutil
import sys
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SOURCE = "dixy_products.json"


def url_code(url):
    part = (url or "").rstrip("/").split("/")[-1]
    m = re.search(r"-([^-]+)$", part)
    return m.group(1) if m else None


def norm(value):
    return str(value or "").replace("ЦТ", "TST").replace("цт", "TST").upper()


def build_pid(code):
    if not code:
        return None
    low = code.lower()
    if low.startswith("tst"):
        return "ЦТ" + code[3:]
    # Прочие буквенные префиксы (DI, 10J, T, D) в базе хранятся в верхнем регистре.
    if re.search(r"[A-Za-z]", code):
        return code.upper()
    return code


def main():
    with open(SOURCE, encoding="utf-8") as f:
        rows = json.load(f)

    existing = {norm(r.get("product_id")) for r in rows if r.get("product_id")}
    mapping = []
    skipped = []

    for row in rows:
        if row.get("product_id"):
            continue
        code = url_code(row.get("url"))
        pid = build_pid(code)
        if not pid:
            skipped.append({"url": row.get("url"), "reason": "нет кода в URL"})
            continue
        if norm(pid) in existing:
            skipped.append({"url": row.get("url"), "reason": f"коллизия {pid}"})
            continue
        if norm(pid) != norm(code):
            skipped.append({"url": row.get("url"), "reason": f"не совпало: {pid} vs {code}"})
            continue
        row["product_id"] = pid
        existing.add(norm(pid))
        mapping.append({
            "url": row.get("url"),
            "url_code": code,
            "product_id": pid,
            "method": "url_translit_tst_to_ct",
        })

    before_empty = len(mapping) + len(skipped)
    print(f"[before] строк без ID: {before_empty}")
    print(f"[plan] восстановить: {len(mapping)}, пропустить: {len(skipped)}")

    if not mapping:
        print("[done] нечего восстанавливать")
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = f"backup_{stamp}"
    os.makedirs(backup_dir, exist_ok=True)
    shutil.copy2(SOURCE, os.path.join(backup_dir, SOURCE))
    print(f"[backup] {backup_dir}\\{SOURCE}")

    tmp = SOURCE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, SOURCE)

    report = {
        "date": datetime.now().isoformat(),
        "restored": len(mapping),
        "skipped": len(skipped),
        "mapping": mapping,
    }
    with open("dixy_id_backfill_20261208.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    empty_after = sum(1 for r in rows if not r.get("product_id"))
    print(f"[after] строк без ID: {empty_after}, с ID: {len(rows) - empty_after}")
    if skipped:
        print("[skipped]")
        for x in skipped[:20]:
            print("  ", x)


if __name__ == "__main__":
    main()
