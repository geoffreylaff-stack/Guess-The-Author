"""Check a work's excerpts word for word against an OCR text of its first printing.

Usage, from build/:
    python3 sources/check_against_print.py "Passing" sources/larsen-passing.txt \
        sources/larsen-passing-1929-ocr.txt "It was the last letter" "A NOTE ON THE TYPE"
    python3 sources/check_against_print.py "Sanctuary" sources/larsen-sanctuary.txt \
        sources/larsen-sanctuary-1930-ocr.txt "On the Southern coast" "END OF STORY" "N THE Southern"

The source file (a text not on Gutenberg) may differ from the printing: modernised
spellings such as "goodbye" for "good-bye", or typos. The OCR text of a scan of the
printing has misreadings of its own. The two are aligned word by word (letters and
apostrophes, lower case; punctuation is not compared). Every place where they differ,
for either reason, is unverified, and any excerpt of the work that touches one is added
to build/review.csv as a drop, so the next build replaces it. Rerun build_excerpts.py,
then this script, until it adds nothing.

The OCR text is cut from the first occurrence of START (or of OCR_START, if given: a large
opening capital is often misread, as "N THE" for "On the") to the next occurrence of END
(the end of the author's text), with runs of spaces treated as one. Running heads and page numbers
(lines of capitals or digits only) and words hyphenated at line ends are joined first.
"""
import csv, difflib, json, pathlib, re, sys

here = pathlib.Path(__file__).resolve().parent.parent
TOK = r"[a-z]+(?:['’-][a-z]+)*"


def words(text):
    return [w.replace("’", "'") for w in re.findall(TOK, text.lower())]


def main(title, source, ocr, start, end, ocr_start=None):
    src = (here / source).read_text(encoding="utf-8-sig").replace("⁠", "").replace("‑", "-")
    src = src[src.index(start):]
    raw = re.sub(r"[ \t]+", " ", (here / ocr).read_text(encoding="utf-8"))
    first = raw.index(ocr_start or start)
    raw = raw[first:raw.index(end, first)]
    raw = re.sub(r"^\s*(?:[A-Z][A-Z -]*|\d{1,3})\s*$", "", raw, flags=re.M)  # running heads, page numbers
    raw = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", raw)                          # line-end hyphens
    a, b = words(src), words(raw)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    bad = set()  # indexes into a (the source's words) that are not confirmed by the printing
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        bad.update(range(i1, i2) if i2 > i1 else (i1 - 1, i1))
    matched = sum(m.size for m in sm.get_matching_blocks())
    print(f"{title}: {matched}/{len(a)} source words match the printing ({matched / len(a):.1%}); "
          f"{len(bad)} unverified")

    quiz = (here.parent / "docs" / "data" / "quiz.js").read_text(encoding="utf-8")
    data = json.loads(quiz[quiz.index("{"):quiz.rindex("}") + 1])
    work_ids = {w["id"] for w in data["works"] if w["title"] == title}
    text = " ".join(a)
    offsets = [m.start() for m in re.finditer(r"\S+", text)]  # word index -> character offset
    review = here / "review.csv"
    rows = list(csv.DictReader(open(review, encoding="utf-8", newline="")))
    known = {r["excerpt_id"] for r in rows}
    added = []
    for e in data["excerpts"]:
        if e["work_id"] not in work_ids or e["id"] in known:
            continue
        ew = " ".join(words(e["text"]))
        hits = [m.start() for m in re.finditer(r"(?<!\S)" + re.escape(ew) + r"(?!\S)", text)]
        if len(hits) != 1:
            added.append((e["id"], "not found once in the source text"))
            continue
        first = offsets.index(hits[0])
        if bad & set(range(first, first + len(ew.split()))):
            added.append((e["id"], "differs from the first printing (OCR check)"))
    with open(review, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n" if open(review, "rb").read().endswith(b"\r\n") else "\n")
        for eid, why in added:
            w.writerow([eid, "drop", why])
    print(f"{len(added)} excerpts added to review.csv as drops")
    return len(added)


if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:7]) else 0)
