"""Copy keep/drop decisions from a filled-in review workbook into build/review.csv.

Usage: python3 import_review.py [path/to/excerpt-review.xlsx]

Rows with a blank Decision are ignored. A new decision replaces an earlier one
for the same excerpt; earlier decisions for excerpts not in this workbook are
kept. Rebuild afterwards (build_excerpts.py) so dropped excerpts are replaced.
"""
import csv, pathlib, sys

import pandas as pd

here = pathlib.Path(__file__).parent
DEFAULT = here.parent / "review" / "excerpt-review.xlsx"
OUT = here / "review.csv"
FIELDS = ["excerpt_id", "decision", "reason", "notes", "work", "text"]


def clean(value):
    return "" if pd.isna(value) else str(value).strip()


def main():
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    sheet = pd.read_excel(src, sheet_name="Excerpts", dtype=str)
    records = {}
    if OUT.exists():
        records = {r["excerpt_id"]: r for r in csv.DictReader(open(OUT, encoding="utf-8"))}

    problems, imported = [], 0
    for _, row in sheet.iterrows():
        decision = clean(row["Decision"]).lower()
        if not decision:
            continue
        if decision not in ("keep", "drop"):
            problems.append(f"{clean(row['ID'])}: decision {decision!r} is not keep or drop")
            continue
        records[clean(row["ID"])] = {"excerpt_id": clean(row["ID"]), "decision": decision,
                                     "reason": clean(row["Reason"]), "notes": clean(row["Notes"]),
                                     "work": clean(row["Work"]), "text": clean(row["Excerpt"])}
        imported += 1

    if problems:
        print("Not imported:\n  " + "\n  ".join(problems))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(records.values(), key=lambda r: (r["work"], r["excerpt_id"])))
    drops = sum(1 for r in records.values() if r["decision"] == "drop")
    print(f"{imported} decisions imported from {src.name}; {OUT.name} now holds {len(records)} "
          f"({drops} drop). Run build_excerpts.py to replace dropped excerpts.")


if __name__ == "__main__":
    main()
