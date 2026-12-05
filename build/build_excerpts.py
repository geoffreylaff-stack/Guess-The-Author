"""Build site/data/quiz.json from the cached Gutenberg texts.

Pipeline per work:
  1. Strip the Project Gutenberg header/footer (between the *** START / *** END lines).
  2. Cut to the author's own text: from start_marker (default: a "Chapter I"
     heading) to end_marker (optional). This drops introductions, contents
     pages and other material not written by the author.
  3. Split into paragraphs and sentences; form candidate excerpts of 1-4
     consecutive sentences, 150-380 characters, from a single paragraph.
  4. Reject candidates that would give the answer away or are not clean prose:
     dialogue, recurring proper nouns (character and place names), words from
     the title, non-English passages, headings, footnote/illustration debris.
  5. Score the rest for "style" (narration, rich vocabulary, full sentences)
     and keep the best candidate from each of EXCERPTS_PER_WORK equal slices
     of the book, so excerpts are spread across the whole work.

The excerpt text is verbatim from the Gutenberg edition except for whitespace
normalisation and removal of the underscores Gutenberg uses to mark italics.
"""
import collections, csv, json, pathlib, re, unicodedata

EXCERPTS_PER_WORK = 12
MIN_CHARS, MAX_CHARS = 150, 380
here = pathlib.Path(__file__).parent
root = here.parent

DEFAULT_START = r"^\s*(CHAPTER|Chapter|CHAP\.)\s+(I|1|ONE|THE FIRST)\b"
STOPWORDS = set("""a an the and or but if of to in on at by for with from as is was were be been
it its he she they we you i his her their our my me him them us this that these those which who whom
what when where while not no so than then there here all any some one would could should will shall
had has have do did done upon into out up down over very more most such only own same too can just""".split())
ALWAYS_OK_CAPS = set("""I O Mr Mrs Miss Dr Sir Lady Lord God Heaven Christian English Englishman
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July
August September October November December Christmas Providence""".split())


def fold(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def strip_gutenberg(raw):
    start = re.search(r"^\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG.*$", raw, re.M | re.I)
    end = re.search(r"^\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG.*$", raw, re.M | re.I)
    if not start or not end:
        raise ValueError("Gutenberg START/END markers not found")
    return raw[start.end():end.start()]


def cut_body(text, start_marker, end_marker):
    """Find where the author's text begins and ends.

    start_marker is either literal opening words of the work (first
    occurrence is used; opening sentences never appear in contents pages) or,
    if it starts with "^", a regex whose last match inside the first 25% of
    the text is used. Empty means DEFAULT_START (a "Chapter I" heading).
    end_marker (optional regex) cuts the text at its first match."""
    if start_marker and not start_marker.startswith("^"):
        pos = text.find(start_marker)
        if pos < 0:
            raise ValueError(f"opening words not found: {start_marker!r}")
        body = text[pos:]
    else:
        pattern = re.compile(start_marker or DEFAULT_START, re.M)
        limit = len(text) * 0.25
        starts = [m.start() for m in pattern.finditer(text) if m.start() < limit]
        if not starts:
            raise ValueError(f"start marker not found: {start_marker or DEFAULT_START}")
        body = text[starts[-1]:]
    if end_marker:
        m = re.search(end_marker, body[100:], re.M)
        if not m:
            raise ValueError(f"end marker not found: {end_marker}")
        body = body[:100 + m.start()]
    return body


def is_verse(lines):
    """Verse and epigraphs: several short lines, most starting with a capital.
    Wrapped prose has long lines that mostly continue mid-sentence."""
    if len(lines) < 2:
        return False
    lengths = sorted(len(l) for l in lines)
    median = lengths[len(lengths) // 2]
    capitalised = sum(1 for l in lines if re.match(r"^[“‘\"']?[A-Z]", l)) / len(lines)
    return (median < 56 and capitalised >= 0.7) or (len(lines) >= 3 and capitalised >= 0.85)


def paragraphs(body):
    body = body.replace("\r\n", "\n")
    body = re.sub(r"\[(Illustration|Footnote|Sidenote)[^\]]*\]", " ", body, flags=re.S)
    for block in re.split(r"\n\s*\n", body):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if is_verse(lines):
            continue  # verse, chapter epigraphs (often by other writers), tables
        para = " ".join(lines)
        para = para.replace("_", "")
        para = re.sub(r"\s+", " ", para).strip()
        if para:
            yield para


SENTENCE_END = re.compile(r"(?<=[.!?])(?=\s+[A-Z])")


def sentences(para):
    parts = [s.strip() for s in SENTENCE_END.split(para) if s.strip()]
    # Re-join splits after abbreviations such as "Mr." or "St.".
    out = []
    for s in parts:
        if out and re.search(r"\b(Mr|Mrs|Dr|St|Sir|Mme|Mlle|Messrs|No|Capt|Col|Gen|Rev)\.$", out[-1]):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def banned_words(paras, title, author_name):
    """Capitalised words that are names: they appear capitalised mid-sentence
    at least 3 times and rarely appear in lower case."""
    caps, lower = collections.Counter(), collections.Counter()
    for p in paras:
        for i, tok in enumerate(re.findall(r"[A-Za-zÀ-ɏ’']+", p)):
            w = tok.strip("’'")
            if not w:
                continue
            if w[0].isupper():
                if i > 0:
                    caps[w] += 1
            else:
                lower[w] += 1
    names = {w for w, n in caps.items()
             if n >= 3 and lower[w.lower()] < n * 0.2 and w not in ALWAYS_OK_CAPS and len(w) > 1}
    for w in re.findall(r"[A-Za-zÀ-ɏ]+", title + " " + author_name):
        if len(w) > 3 and w.lower() not in STOPWORDS:
            names.add(w)
            names.add(w.capitalize())
    return names


# Editorial choice: excerpts containing racial or ethnic slurs are not used as quiz prompts.
SLURS = re.compile(r"\b(nigger|niggers|nigga|darkey|darkeys|darky|darkies|coon|coons|chink|chinks|"
                   r"jap|japs|kike|kikes|wop|wops|dago|dagoes|squaw|squaws|redskin|redskins|half-breed|"
                   r"sambo|pickaninny|pickaninnies|gook)\b", re.I)
QUOTE_MARKS = re.compile(r"[\"“”]|(^|\s)[‘']")
DEBRIS = re.compile(r"\b(CHAPTER|Chapter|VOLUME|Transcriber|Gutenberg|Footnote|Illustration)\b|\[|\]|\*|\d{3,}|[A-Z]{4,}")


def acceptable(text, names):
    if not (MIN_CHARS <= len(text) <= MAX_CHARS):
        return False
    if not re.match(r"^[A-Z]", text) or not re.search(r"[.!?]$", text):
        return False
    if QUOTE_MARKS.search(text) or DEBRIS.search(text) or SLURS.search(text):
        return False
    words = re.findall(r"[A-Za-zÀ-ɏ]+", text)
    if len(words) < 20:
        return False
    if any(w in names for w in words):
        return False
    # Mostly-English check: share of common function words.
    if sum(w.lower() in STOPWORDS for w in words) / len(words) < 0.25:
        return False
    return True


def style_score(text):
    words = re.findall(r"[A-Za-z]+", text.lower())
    content = [w for w in words if w not in STOPWORDS]
    richness = len(set(content)) / max(1, len(content))
    long_words = sum(len(w) >= 7 for w in content) / max(1, len(content))
    length_fit = 1 - abs(len(text) - 270) / 270
    first_person_dialogue = text.count("you") * 0.02
    return richness + 0.6 * long_words + 0.5 * length_fit - first_person_dialogue


def candidates(paras, names):
    for idx, para in enumerate(paras):
        sents = sentences(para)
        for i in range(len(sents)):
            for j in range(i + 1, min(i + 5, len(sents) + 1)):
                text = " ".join(sents[i:j])
                if len(text) > MAX_CHARS:
                    break
                if acceptable(text, names):
                    yield idx, text


def display_name(catalog_name):
    """'Wells, H. G. (Herbert George)' -> 'H. G. Wells'."""
    name = re.sub(r"\s*\([^)]*\)", "", catalog_name)
    last, _, first = name.partition(", ")
    return f"{first} {last}".strip()


def main():
    authors = {r["author_key"]: r for r in csv.DictReader(open(here / "authors.csv", encoding="utf-8"))}
    works = list(csv.DictReader(open(here / "works.csv", encoding="utf-8")))
    out_authors, out_works, out_excerpts, report = [], [], [], []

    for key, a in authors.items():
        out_authors.append({"id": a["author_id"], "name": a["display_name"], "born": a["born_display"],
                            "died": a["died_display"], "birth_year": int(a["birth_year"])})

    errors = []
    for n, w in enumerate(works):
        a = authors[w["author_key"]]
        text = ""
        try:
            # Multi-file works give one start marker per file, separated by " || ".
            starts = (w.get("start_marker") or "").split(" || ")
            for k, pg_id in enumerate(w["pg_ids"].split()):
                raw = (here / "cache" / f"pg{pg_id}.txt").read_text(encoding="utf-8-sig")
                marker = starts[k] if k < len(starts) else ""
                text += cut_body(strip_gutenberg(raw), marker, w.get("end_marker")) + "\n\n"
        except ValueError as err:
            errors.append(f"{w['title']}: {err}")
            continue
        paras = list(paragraphs(text))
        names = banned_words(paras, w["title"], a["display_name"])
        cands = list(candidates(paras, names))
        slices = collections.defaultdict(list)
        for idx, t in cands:
            slices[idx * EXCERPTS_PER_WORK // len(paras)].append(t)
        chosen = [max(slices[s], key=style_score) for s in sorted(slices)][:EXCERPTS_PER_WORK]
        work_id = f"w{n + 1}"
        out_works.append({"id": work_id, "author_id": a["author_id"], "title": w["title"],
                          "published": w["pub_display"], "note": w["pub_note"],
                          "gutenberg_ids": w["pg_ids"].split()})
        for k, t in enumerate(chosen):
            out_excerpts.append({"id": f"{work_id}e{k + 1}", "work_id": work_id, "text": t})
        report.append((w["title"], len(paras), len(cands), len(chosen)))

    data = {"authors": out_authors, "works": out_works, "excerpts": out_excerpts}
    # Written as a script so the site also works when opened straight from disk (file://).
    dest = root / "site" / "data" / "quiz.js"
    dest.write_text("window.QUIZ_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    for title, p, c, k in report:
        flag = "  <-- few excerpts" if k < EXCERPTS_PER_WORK else ""
        print(f"{title[:40]:40} paragraphs {p:5}  candidates {c:5}  kept {k:2}{flag}")
    for e in errors:
        print("ERROR", e)
    if errors:
        raise SystemExit(f"{len(errors)} works failed; quiz.json written without them")
    print(f"\n{len(out_authors)} authors, {len(out_works)} works, {len(out_excerpts)} excerpts -> {dest}")


if __name__ == "__main__":
    main()
