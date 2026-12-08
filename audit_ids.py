"""Сквозной аудит целостности product_id по трём базам.

Правило: product_id должен совпадать с кодом в хвосте URL.
Для Дикси допускается транслитерация ЦТ -> TST.
Скрипт только читает данные и пишет отчёт в reports/.
"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def tail(url):
    return (url or "").rstrip("/").split("/")[-1]


def url_code(url):
    part = tail(url)
    m = re.search(r"-([^-]+)$", part)
    return m.group(1) if m else None


def norm(value):
    return str(value or "").replace("ЦТ", "TST").replace("цт", "TST").upper()


def audit(name, rows, id_field="product_id"):
    ids = [str(r.get(id_field) or "") for r in rows]
    empty = sum(1 for x in ids if not x)
    counts = Counter(x for x in ids if x)
    duplicates = {k: v for k, v in counts.items() if v > 1}

    literal = normalized = no_code = mismatch = 0
    unfixable = []
    repairable = []

    for row, pid in zip(rows, ids):
        code = url_code(row.get("url"))
        if not code:
            no_code += 1
            if not pid:
                unfixable.append({"url": row.get("url"), "reason": "нет кода в URL и нет ID"})
            continue
        if not pid:
            repairable.append({"url": row.get("url"), "url_code": code})
            continue
        if str(pid).lower() in tail(row.get("url")).lower():
            literal += 1
        if norm(pid) == norm(code):
            normalized += 1
        else:
            mismatch += 1
            unfixable.append({
                "url": row.get("url"),
                "product_id": pid,
                "url_code": code,
                "reason": "ID не совпадает с URL даже после нормализации",
            })

    total = len(rows)
    return {
        "name": name,
        "rows": total,
        "empty": empty,
        "unique": len(counts),
        "duplicates": len(duplicates),
        "duplicate_extra": sum(v - 1 for v in duplicates.values()),
        "literal": literal,
        "normalized": normalized,
        "mismatch": mismatch,
        "no_url_code": no_code,
        "repairable": repairable,
        "unfixable": unfixable,
    }


def pct(n, total):
    return f"{n * 100 / total:.2f}%" if total else "—"


def main():
    bases = [
        ("Перекрёсток", "perekrestok_products.json"),
        ("Пятёрочка", "pyaterochka_products.json"),
        ("Дикси — товары", "dixy_products.json"),
        ("Дикси — детали", "dixy_details.json"),
    ]
    results = []
    for name, path in bases:
        if not os.path.exists(path):
            print(f"[skip] {path}")
            continue
        results.append(audit(name, load(path)))

    lines = [
        "# Аудит целостности product_id",
        "",
        f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Правило: `product_id` = код в хвосте URL. Для Дикси допускается `ЦТ -> TST`.",
        "",
        "| База | Строк | Пустой ID | Дублей | Literal tail | Нормализованный tail | Неисправимых |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| {r['name']} | {r['rows']} | {r['empty']} | {r['duplicates']} | "
            f"{r['literal']} ({pct(r['literal'], r['rows'])}) | "
            f"{r['normalized']} ({pct(r['normalized'], r['rows'])}) | "
            f"{len(r['unfixable'])} |"
        )

    lines += ["", "## Детали", ""]
    for r in results:
        lines += [
            f"### {r['name']}",
            "",
            f"- строк: **{r['rows']}**",
            f"- пустой `product_id`: **{r['empty']}**",
            f"- уникальных ID: **{r['unique']}**, дублей: **{r['duplicates']}** "
            f"(лишних строк: {r['duplicate_extra']})",
            f"- literal tail match: **{r['literal']}** ({pct(r['literal'], r['rows'])})",
            f"- нормализованный tail match: **{r['normalized']}** "
            f"({pct(r['normalized'], r['rows'])})",
            f"- несовпадений ID vs URL: **{r['mismatch']}**",
            f"- URL без кода: **{r['no_url_code']}**",
            f"- восстановимо из URL: **{len(r['repairable'])}**",
            f"- неисправимых: **{len(r['unfixable'])}**",
            "",
        ]
        if r["repairable"][:5]:
            lines.append("Примеры восстановимых из URL:")
            for x in r["repairable"][:5]:
                lines.append(f"- `{x['url_code']}` <- {x['url']}")
            lines.append("")
        if r["unfixable"][:10]:
            lines.append("Неисправимые:")
            for x in r["unfixable"][:10]:
                lines.append(f"- {x}")
            lines.append("")

    report = "\n".join(lines)
    os.makedirs("reports", exist_ok=True)
    out = "reports/id_integrity_" + datetime.now().strftime("%Y-%m-%d") + ".md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(report + "\n")

    print(report)
    print(f"\n[report] {out}")

    # JSON-снимок для машинной сверки
    with open("reports/id_integrity_latest.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
