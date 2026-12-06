"""Write review/excerpt-review.xlsx: one row per excerpt for a human to mark keep or drop.

Decisions already recorded in build/review.csv are filled in, so a regenerated
workbook only leaves new or replacement excerpts blank. After reviewing, run
import_review.py to copy the decisions back into build/review.csv, then rebuild.
"""
import csv, json, pathlib, re

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

here = pathlib.Path(__file__).parent
root = here.parent
DEST = root / "review" / "excerpt-review.xlsx"

DECISIONS = ["keep", "drop"]
REASONS = ["names a character", "names a place", "gives away the book", "not the author's words",
           "garbled or cut off", "offensive", "weak prompt", "other"]
HEADERS = ["ID", "Author", "Work", "#", "Kind", "Excerpt", "Possible names", "Decision", "Reason", "Notes"]

# Capitalised words that are ordinary at the start of a clause or are never names.
COMMON = set("""I O Oh Ah Mr Mrs Miss Dr Sir Lady Lord God Heaven Christian English England London Sunday Monday Tuesday
Wednesday Thursday Friday Saturday January February March April May June July August September October November
December Christmas Providence French Paris Madam Madame Mamma Papa Mama Mother Father Aunt Uncle Master Mistress
Captain Doctor Bible Church Nature Fortune Yes No Well Now Here There Then The This That What Which Who How""".split())

FONT = "Arial"
EDIT_FILL = PatternFill("solid", start_color="FFF2CC")   # cells the reviewer fills in
HEAD_FILL = PatternFill("solid", start_color="7A2E1F")
THIN = Side(style="thin", color="D9D9D9")


def load_quiz():
    src = (root / "docs" / "data" / "quiz.js").read_text(encoding="utf-8")
    return json.loads(src[src.index("{"):src.rindex("}") + 1])


def load_decisions():
    path = here / "review.csv"
    if not path.exists():
        return {}
    return {r["excerpt_id"]: r for r in csv.DictReader(open(path, encoding="utf-8"))}


def possible_names(text):
    """Capitalised words that do not start a sentence or quotation: candidates for a missed name."""
    found = []
    for m in re.finditer(r"\b([A-Z][a-zà-ÿ]+)\b", text):
        before = text[:m.start()]
        if not before.strip() or re.search(r"[.!?:;—][”’\"]?\s*[“‘\"]?$|[“‘\"(]\s*$|\n\s*$", before):
            continue
        word = m.group(1)
        if word not in COMMON and word not in found:
            found.append(word)
    return ", ".join(found)


def main():
    data = load_quiz()
    decisions = load_decisions()
    authors = {a["id"]: a for a in data["authors"]}
    works = {w["id"]: w for w in data["works"]}
    position = {}
    rows = []
    for e in data["excerpts"]:
        w = works[e["work_id"]]
        position[e["work_id"]] = position.get(e["work_id"], 0) + 1
        d = decisions.get(e["id"], {})
        rows.append([e["id"], authors[w["author_id"]]["name"], w["title"], position[e["work_id"]],
                     e["kind"] + (f": {e['poem']}" if e.get("poem") else ""), e["text"], possible_names(e["text"]),
                     d.get("decision", ""), d.get("reason", ""), d.get("notes", "")])
    rows.sort(key=lambda r: (r[1], r[2], r[3]))

    wb = Workbook()

    # --- Instructions ---------------------------------------------------------
    ins = wb.active
    ins.title = "Instructions"
    lines = [
        ("Guess the Author: excerpt review", True),
        ("", False),
        ("Each row on the Excerpts sheet is one quiz prompt. Read the excerpt and fill in the yellow columns.", False),
        ("Decision (H): choose keep or drop. Leave blank if you have not reviewed it yet.", False),
        ("Reason (I): when you choose drop, say why. Pick from the list.", False),
        ("Notes (J): optional free text.", False),
        ("Do not edit columns A–G. Column A (ID) links your decision to the excerpt.", False),
        ("Kind (E): narration or dialogue (novels, stories, essays); verse or speech (plays); for poetry,", False),
        ("verse and the title of the poem.", False),
        ("", False),
        ("Possible names (G) lists capitalised words in the middle of a sentence. Most are harmless (places,", False),
        ("titles, exclamations), but check them: a character's name here gives the book away.", False),
        ("", False),
        ("Drop an excerpt if it: names a character or a telling place; gives away the book; quotes another", False),
        ("writer at length; is garbled or cut off mid-thought; or is offensive or a weak prompt. For plays, also", False),
        ("drop any excerpt that contains a stage direction or a speaker's name: only spoken lines belong.", False),
        ("", False),
        ("When you are done, send the file back. A dropped excerpt is replaced by the next-best passage", False),
        ("from the same part of the book, and replacements appear unreviewed in the next version of this sheet.", False),
        ("", False),
        ("Example of a filled-in row (not part of the data):", True),
    ]
    for i, (text, bold) in enumerate(lines, start=1):
        c = ins.cell(row=i, column=1, value=text)
        c.font = Font(name=FONT, bold=bold, size=14 if i == 1 else 11)
    ex_row = len(lines) + 1
    example = ["x0000000000", "George Eliot", "Middlemarch", 7, "narration",
               "[excerpt text appears here; in this example it mentions “Will”]", "Will",
               "drop", "names a character", "Will = Will Ladislaw, a main character"]
    for j, (h, v) in enumerate(zip(HEADERS, example), start=1):
        ins.cell(row=ex_row, column=j, value=h).font = Font(name=FONT, bold=True)
        c = ins.cell(row=ex_row + 1, column=j, value=v)
        c.font = Font(name=FONT, italic=True, color="595959")
        if j >= 8:
            c.fill = EDIT_FILL
    ins.column_dimensions["A"].width = 110

    # --- Excerpts -------------------------------------------------------------
    ws = wb.create_sheet("Excerpts")
    ws.append(HEADERS)
    for r in rows:
        ws.append(r)
    widths = {"A": 13, "B": 20, "C": 24, "D": 4, "E": 18, "F": 90, "G": 18, "H": 10, "I": 20, "J": 28}
    for col, wdt in widths.items():
        ws.column_dimensions[col].width = wdt
    for c in ws[1]:
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(vertical="center")
    n = len(rows) + 1
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            c.font = Font(name=FONT, size=10)
            c.alignment = Alignment(vertical="top", wrap_text=c.column_letter in "EFGIJ")
            c.border = Border(bottom=THIN)
            if c.column_letter in "HIJ":
                c.fill = EDIT_FILL
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:J{n}"

    lists = wb.create_sheet("Lists")
    for i, v in enumerate(DECISIONS, start=1):
        lists.cell(row=i, column=1, value=v)
    for i, v in enumerate(REASONS, start=1):
        lists.cell(row=i, column=2, value=v)
    lists.sheet_state = "hidden"
    dv_dec = DataValidation(type="list", formula1=f"=Lists!$A$1:$A${len(DECISIONS)}", allow_blank=True)
    dv_rea = DataValidation(type="list", formula1=f"=Lists!$B$1:$B${len(REASONS)}", allow_blank=True)
    for dv in (dv_dec, dv_rea):
        dv.error = "Choose a value from the list."
        dv.showErrorMessage = True
        ws.add_data_validation(dv)
    dv_dec.add(f"H2:H{n}")
    dv_rea.add(f"I2:I{n}")
    ws.conditional_formatting.add(f"A2:J{n}", FormulaRule(formula=['$H2="drop"'],
                                  fill=PatternFill("solid", start_color="F8D7D3")))
    ws.conditional_formatting.add(f"A2:J{n}", FormulaRule(formula=['$H2="keep"'],
                                  fill=PatternFill("solid", start_color="DCEBD8")))

    # --- Progress (formulas) --------------------------------------------------
    pr = wb.create_sheet("Progress", 1)
    pr["A1"] = "Review progress"
    pr["A1"].font = Font(name=FONT, bold=True, size=14)
    summary = [("Excerpts", f"=COUNTA(Excerpts!A2:A{n})"),
               ("Reviewed", f"=COUNTA(Excerpts!H2:H{n})"),
               ("Kept", f'=COUNTIF(Excerpts!H2:H{n},"keep")'),
               ("Dropped", f'=COUNTIF(Excerpts!H2:H{n},"drop")'),
               ("Still to review", "=B3-B4"),
               ("Share reviewed", "=IF(B3=0,0,B4/B3)")]
    for i, (label, formula) in enumerate(summary, start=3):
        pr.cell(row=i, column=1, value=label).font = Font(name=FONT)
        c = pr.cell(row=i, column=2, value=formula)
        c.font = Font(name=FONT)
        c.number_format = "0%" if label == "Share reviewed" else "#,##0"
    top = 11
    for j, h in enumerate(["Work", "Author", "Excerpts", "Reviewed", "Dropped"], start=1):
        c = pr.cell(row=top, column=j, value=h)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
    seen = []
    for r in rows:
        if (r[2], r[1]) not in seen:
            seen.append((r[2], r[1]))
    for i, (title, author) in enumerate(seen, start=top + 1):
        pr.cell(row=i, column=1, value=title)
        pr.cell(row=i, column=2, value=author)
        pr.cell(row=i, column=3, value=f"=COUNTIFS(Excerpts!$C$2:$C${n},A{i},Excerpts!$B$2:$B${n},B{i})")
        pr.cell(row=i, column=4, value=f'=COUNTIFS(Excerpts!$C$2:$C${n},A{i},Excerpts!$B$2:$B${n},B{i},Excerpts!$H$2:$H${n},"<>")')
        pr.cell(row=i, column=5, value=f'=COUNTIFS(Excerpts!$C$2:$C${n},A{i},Excerpts!$B$2:$B${n},B{i},Excerpts!$H$2:$H${n},"drop")')
        for j in range(1, 6):
            pr.cell(row=i, column=j).font = Font(name=FONT, size=10)
    for col, wdt in {"A": 38, "B": 26, "C": 10, "D": 10, "E": 10}.items():
        pr.column_dimensions[col].width = wdt
    pr.freeze_panes = f"A{top + 1}"

    DEST.parent.mkdir(exist_ok=True)
    wb.save(DEST)
    reviewed = sum(1 for r in rows if r[7])
    print(f"{len(rows)} excerpts ({reviewed} already reviewed) -> {DEST}")


if __name__ == "__main__":
    main()
