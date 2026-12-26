"""Build docs/data/quiz.js from the cached Gutenberg texts.

Pipeline per work:
  1. Strip the Project Gutenberg header/footer (between the *** START / *** END lines).
  2. Cut to the author's own text: from start_marker (default: a "Chapter I"
     heading) to end_marker (optional). This drops introductions, contents
     pages and other material not written by the author.
  3. Split into paragraphs and sentences; form candidate excerpts of 1-4
     consecutive sentences, 150-380 characters, from a single paragraph.
  4. Reject candidates that would give the answer away or are not clean prose:
     recurring proper nouns (character and place names), a title such as
     "Mr." followed by any name, words from the title, non-English passages,
     headings, footnote/illustration debris. Dialogue is allowed only when
     every quotation opens and closes inside the excerpt.
  5. Score the rest for "style" (narration, rich vocabulary, full sentences)
     and keep the best candidate from each of EXCERPTS_PER_WORK equal slices
     of the book, so excerpts are spread across the whole work. Every third
     slice prefers a dialogue excerpt, up to MAX_DIALOGUE per work.
  6. An author with fewer than AUTHOR_MIN excerpts gets more from its works'
     unused passages (top_up_author); the excerpts chosen in step 5 stay.

Excerpts marked "drop" in build/review.csv (the drop list; see the README)
are never chosen; their slice uses its next-best passage. Each excerpt's ID is
derived from its work and text, so it stays the same across rebuilds and a
drop keeps pointing at the right passage.

The excerpt text is verbatim from the Gutenberg edition except for whitespace
normalisation and removal of the underscores Gutenberg uses to mark italics.
"""
import collections, csv, hashlib, json, pathlib, re, unicodedata
import stamp_version  # build/stamp_version.py

EXCERPTS_PER_WORK = 25
# An author with fewer excerpts than this gets more from its works (top_up_author).
AUTHOR_MIN = 50
# At most this many excerpts per work may contain dialogue. Dialogue is offered
# in every third slice of the book, so it is spread through the whole work.
MAX_DIALOGUE = EXCERPTS_PER_WORK // 3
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


def source_body(src):
    """A work's text without Gutenberg's header and licence. src is a Gutenberg ebook ID, or
    file:NAME for a public-domain text not on Gutenberg, kept in build/sources/NAME."""
    if src.startswith("file:"):
        # These files hold one paragraph per line. Word joiners (U+2060), which some
        # ebook typesetting puts beside dashes and ellipses, are invisible: removed.
        # Non-breaking hyphens (U+2011, as in "N‑no") become plain hyphens.
        text = (here / "sources" / src[5:]).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        return "\n\n".join(text.replace("\u2060", "").replace("\u2011", "-").split("\n"))
    return strip_gutenberg((here / "cache" / f"pg{src}.txt").read_text(encoding="utf-8-sig"))


def cut_body(text, start_marker, end_marker):
    """Find where the author's text begins and ends.

    start_marker is either literal opening words of the work (first
    occurrence is used; opening sentences never appear in contents pages) or,
    if it starts with "^", a regex whose last match inside the first 25% of
    the text is used; if it starts with "^^", a regex whose last match anywhere
    is used. Empty means DEFAULT_START (a "Chapter I" heading).
    end_marker (optional regex) cuts the text at its first match."""
    if start_marker and start_marker.startswith("^^"):
        # "^^regex": the last match anywhere (a section deep inside a larger volume).
        starts = [m.start() for m in re.finditer(start_marker[1:], text, re.M)]
        if not starts:
            raise ValueError(f"start marker not found: {start_marker}")
        body = text[starts[-1]:]
    elif start_marker and not start_marker.startswith("^"):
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


def exclude_sections(text, spec):
    """Remove sections written by someone else ("No. 97." of the Rambler is by
    Richardson). spec is "START >> END", several joined by " ;; ": each section
    runs from a line matching START to the next line matching END."""
    for pair in filter(None, spec.split(" ;; ")):
        start, _, end = pair.partition(" >> ")
        start_re, end_re = re.compile(start, re.M), re.compile(end, re.M)
        found = 0
        while True:
            m = start_re.search(text)
            if not m:
                break
            e = end_re.search(text, m.end())
            text = text[:m.start()] + (text[e.start():] if e else "")
            found += 1
        if not found:
            raise ValueError(f"excluded section not found: {start}")
    return text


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
    in_note = False
    for block in re.split(r"\n\s*\n", body):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        indented = bool(re.match(r"^\s{2,}\S", block.lstrip("\n")))
        # A footnote's text ("{4} These fairy-mounts are…"), and any further indented
        # paragraphs of the same note. Kept as a placeholder that yields no excerpts,
        # so paragraph positions (and slices) don't shift.
        in_note = bool(lines) and (re.match(r"^[{\[]\d+[}\]]", lines[0]) is not None or (in_note and indented))
        if in_note:
            yield "[footnote]"
            continue
        if is_verse(lines):
            continue  # verse, chapter epigraphs (often by other writers), tables
        para = " ".join(lines)
        para = para.replace("_", "")
        para = re.sub(r"\s+", " ", para).strip()
        if para:
            yield para


# A sentence ends at . ! or ?, optionally followed by a closing quotation mark,
# before whitespace and a capital (optionally after an opening quotation mark).
SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][”’\"]))(?=\s+[“‘\"]?[A-Z])")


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


def banned_words(paras, title, author_name, raw=""):
    """Capitalised words that are names: they appear capitalised mid-sentence
    at least 3 times and rarely appear in lower case. In a 17th- or 18th-century
    printing that capitalises most nouns but italicises names ("the _Prince_ lov'd
    his Arms"), the italicised words are the names instead, as for plays."""
    caps, lower = collections.Counter(), collections.Counter()
    for p in paras:
        for i, tok in enumerate(re.findall(r"[A-Za-zÀ-ɏ]+", p)):
            w = tok
            if not w:
                continue
            if w[0].isupper():
                if i > 0:
                    caps[w] += 1
            else:
                lower[w] += 1
    names = {w for w, n in caps.items()
             if n >= 3 and lower[w.lower()] < n * 0.2 and w not in ALWAYS_OK_CAPS and len(w) > 1}
    italic = collections.Counter(re.findall(r"_([A-Z][a-zà-ÿ]+)", raw) +
                                 re.findall(r"_[A-Z][a-zà-ÿ]+ ([A-Z][a-zà-ÿ]+)_", raw))
    # Such a printing capitalises over 12% of the words that follow a lower-case word
    # or a comma (Oroonoko: 17%); later texts, even with many names, stay under 8%.
    after_lower = re.findall(r"(?<=[a-z,;] )[A-Za-z]", raw)
    old_printing = sum(c.isupper() for c in after_lower) > 0.12 * max(1, len(after_lower))
    if old_printing and len(names) > 150 and sum(italic.values()) >= 50:
        every_cap = collections.Counter(re.findall(r"\b[A-Z][a-zà-ÿ]+\b", raw))
        names = {w for w in italic if w not in ALWAYS_OK_CAPS and w.lower() not in STOPWORDS
                 and italic[w] * 2 >= every_cap[w]}
    for w in re.findall(r"[A-Za-zÀ-ɏ]+", title + " " + author_name):
        if len(w) > 3 and w.lower() not in STOPWORDS:
            names.add(w)
            names.add(w.capitalize())
    return names


# Editorial choice: excerpts containing racial or ethnic slurs are not used as quiz prompts.
SLURS = re.compile(r"\b(nigger|niggers|nigga|niggah|niggahs|darkey|darkeys|darky|darkies|coon|coons|chink|chinks|"
                   r"jap|japs|kike|kikes|wop|wops|dago|dagoes|squaw|squaws|redskin|redskins|half-breed|"
                   r"sambo|pickaninny|pickaninnies|gook)\b", re.I)
# Any quotation mark: double quotes, a single quote opening a quotation, or one closing it
# after punctuation ("spell.’"). An apostrophe inside or after a word does not count.
QUOTE_MARKS = re.compile(r"[\"“”]|(^|[\s(\[—-])[‘']|[.,!?;:—-][’'](?=\s|$|[—\-”\"])")
# Words that a straight ' starts as an elision, not as a quotation: 'tis, 'em, 'Sdeath...
ELISIONS = set("""tis twas twere twill twould twon twixt tween em gan mongst mong cause bout fore neath gainst
til till twasn tisn twouldn t s d ll e im er ere ave ad ow ome ouse alf opes sdeath slife slight sblood sfoot swounds
zounds las pon od odso st n un cepting cept egad gad strewth shun nuff cos coz scuse kerchief prentice possum""".split())
# "Mr. Darcy", "Miss Bates": a courtesy title followed by any capitalised word.
TITLED_NAME = re.compile(r"\b(Mr|Mrs|Miss|Dr|Sir|Lady|Lord|Captain|Capt|Colonel|Col|Mme|Madame|Mlle|Monsieur)\.?\s+[A-Z]")


def straight_quotes_ok(text):
    """True if the straight double quotes in text open and close in turn.
    A " opens a quotation when it follows the start, a space, a dash or a bracket
    and comes before a word; otherwise it closes one. So a passage that starts
    partway through a speech ('...at Poona," he continued, "I managed...') fails
    even though its quotes pair up. In verse, a " at the start of a line while a
    quotation is open continues it (an old convention for speeches over several lines)."""
    open_ = False
    for i, ch in enumerate(text):
        if ch != '"':
            continue
        prev = text[i - 1] if i else "\n"
        nxt = text[i + 1] if i + 1 < len(text) else " "
        if (prev.isspace() or prev in "-—([“‘") and not nxt.isspace():
            if open_ and prev != "\n":
                return False
            open_ = True
        elif open_:
            open_ = False
        else:
            return False
    return not open_


def straight_singles_ok(text):
    """True if straight single quotes used as quotation marks open and close in turn.
    A straight ' is also an elision ('tis, goin') or a plural possessive (boys'), so:
    - it opens a quotation at the start of the text or a line, after a dash, bracket or
      double quote, or after punctuation or a closing bracket and a space, unless the
      word is an elision;
    - after a word and a space ("her 'blarney,' as") it opens only if a closing mark
      after punctuation follows later (otherwise it is an elision such as "keep 'em");
    - after punctuation (",' " ".' " "!'") it closes a quotation, and the text fails
      if none is open (the passage starts partway through a speech);
    - after a letter ("mine'--", "hurt';", "farther' was") it closes an open quotation;
      if a closing mark after punctuation still follows, that ' was an elision (goin').
    A text that ends with a quotation open fails. In verse, a ' at the start of a line
    while a quotation is open continues it."""
    open_ = weak_closed = False
    for i, ch in enumerate(text):
        if ch != "'":
            continue
        prev = text[i - 1] if i else "\n"
        nxt = text[i + 1] if i + 1 < len(text) else " "
        word = re.match(r"[A-Za-z]*", text[i + 1:]).group(0).lower()
        before = text[:i].rstrip(" ")
        if nxt.isalpha() and word not in ELISIONS and (
                prev == "\n" or prev in '—-"“([' or (prev == " " and before[-1:] in ",.;:!?—-)]")):
            if open_ and prev != "\n":
                return False
            open_, weak_closed = True, False
        elif nxt.isalpha() and word not in ELISIONS and prev == " " and before[-1:].isalpha():
            if not open_ and re.search(r"[.,!?;:—-]'(?=\s|$|[\"”—)-])", text[i + 1:]):
                open_, weak_closed = True, False
        elif prev in ".,!?;:—-" and (i + 1 == len(text) or nxt.isspace() or nxt in '"”—-)'):
            if open_:
                open_ = False
            elif weak_closed:
                weak_closed = False  # the earlier ' after a letter was an elision
            else:
                return False
            weak_closed = False
        elif prev.isalpha() and (i + 1 == len(text) or nxt.isspace() or nxt in ".,!?;:—-\"”)"):
            if open_:
                open_, weak_closed = False, True
    return not open_


def quotes_balanced(text):
    """True if every quotation in text opens and closes inside it, in order.
    Curly double quotes must nest properly; straight double quotes must pair up
    and open and close in turn (straight_quotes_ok), and so must straight single
    quotes used as quotation marks (straight_singles_ok). A curly single quote opens
    after whitespace, a dash or a bracket. A ’ after punctuation ("lover!’") closes a
    quotation, and the text fails if none is open: the passage started partway
    through a speech. A ’ after a letter closes an open quotation provisionally: if a
    ’ after punctuation still follows, the first was an elision ("Ware o’ the pommy,
    ma’am: ’twill spoil yer gown.’"). Any other ’ is an apostrophe. Verse is passed
    with its line breaks."""
    if text.count('"') % 2 or not straight_quotes_ok(text) or not straight_singles_ok(text):
        return False
    depth_double = depth_single = 0
    weak_closed = False
    for i, ch in enumerate(text):
        prev = text[i - 1] if i else "\n"
        ends = i + 1 == len(text) or text[i + 1] in " \n—-”" or not text[i + 1].isalpha()
        if ch == "“":
            depth_double += 1
        elif ch == "”":
            depth_double -= 1
            if depth_double < 0:
                return False
        elif ch == "‘" and prev in " \n—-([“":
            depth_single += 1
            weak_closed = False
        elif ch == "’" and prev in ".,!?;:—-" and ends:
            if depth_single:
                depth_single -= 1
            elif weak_closed:
                weak_closed = False  # the earlier ’ after a letter was an elision
            else:
                return False  # closes a quotation that opened before the passage ("lover!’—If you")
            weak_closed = False
        elif ch == "’" and depth_single and ends:
            depth_single -= 1
            weak_closed = True
    return depth_double == 0 and depth_single == 0


DEBRIS = re.compile(r"\b(CHAPTER|Chapter|VOLUME|Transcriber|Gutenberg|Footnote|Illustration)\b|\[|\]|[{}]|\*|\d{3,}|[A-Z]{4,}")


def name_pattern(names):
    """Match a banned name, or any word that starts with a banned name of five
    or more letters ("Lilliput" also blocks "Lilliputians")."""
    long_names = sorted((n for n in names if len(n) >= 5), key=len, reverse=True)
    parts = [re.escape(n) + r"[A-Za-zÀ-ɏ]*" for n in long_names]
    parts += [re.escape(n) + r"\b" for n in names if len(n) < 5]
    return re.compile(r"\b(?:" + "|".join(parts) + r")") if parts else None


def classify(text, names):
    """Return "narration" or "dialogue" if text is a usable excerpt, else None."""
    if not (MIN_CHARS <= len(text) <= MAX_CHARS):
        return None
    if not re.match(r"^[“‘\"]?[A-Z]", text) or not re.search(r"[.!?][”’\"]?$", text):
        return None
    if DEBRIS.search(text) or SLURS.search(text) or TITLED_NAME.search(text):
        return None
    words = re.findall(r"[A-Za-zÀ-ɏ]+", text)
    if len(words) < 20:
        return None
    if names.pattern is not None and names.pattern.search(text):
        return None
    # Mostly-English check: share of common function words.
    if sum(w.lower() in STOPWORDS for w in words) / len(words) < 0.25:
        return None
    if not QUOTE_MARKS.search(text):
        return "narration"
    return "dialogue" if quotes_balanced(text) else None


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
                kind = classify(text, names)
                if kind:
                    yield idx, kind, text


# --- Plays ---------------------------------------------------------------------
# Plays are quoted from spoken lines only. Speaker labels, stage directions,
# act and scene headings, and cast lists are never part of an excerpt. A stage
# direction splits a speech into separate pieces, and an excerpt never joins
# two pieces, so every excerpt is one continuous run of the printed text.
# Verse keeps its line breaks; prose speeches follow the same sentence rules
# as novels.

VERSE_MIN_LINES, VERSE_MAX_LINES = 3, 10
# Words that start a line in capitals but are headings or directions, not speakers.
NOT_SPEAKERS = set("""ACT ACTUS ACTVS SCENE SCENA SCENES ENTER ENTERS EXIT EXEUNT EXEVNT EXEUNT. RE-ENTER MANET MANENT
FINIS END CURTAIN PROLOGUE EPILOGUE PERSONS CHARACTERS DRAMATIS PERSONAE THE AND OF A AN TO IN ALL BOTH OMNES
CONTENTS INTRODUCTION PREFACE NOTE NOTES FOOTNOTES TIME PLACE SONG""".split())
SHORT_WORD_LABELS = {"IN"}
COURTESY = r"(?:Mrs|Mr|Sir|Lady|Lord|Dr|St|Don|Dona|Doña|Monsieur|Madame)\.?\s+"
# "HAMLET." / "FIRST MURDERER." / "MRS. MAR." / "1 AVOC:" / "Mrs. MALAPROP" / "ANNA--" / "VIVIE [decisively]"
# Also labels with an initial, as in Dyce's Middleton: "SIR B.", "FIRST C.", "C. GIRL.".
CAPS_LABEL = re.compile(rf"^_?((?:{COURTESY})?(?:\d\s+)?(?:[A-Z]\.\s(?=[A-Z]{{2}}))?[A-Z][A-Z’'\-]+\.?"
                        rf"(?:\s+(?:[A-Z][A-Z’'\-]+\.?|[A-Z](?=\.)|of|de|the|la|le)){{0,3}})_?"
                        r"(?=\s*$|\s*[.:]|\s*--|\s*—|\s+[\[(]|\s{2,})")
# "Lodo.   Your sister…" / "_Arch_. Why…"
# Also "_Cha._ Ha!" (full stop inside the italics) and "Sir _Geo._ There…" (title before the label).
TITLE_LABEL = re.compile(r"^(?:(?:Sir|Lady|Mrs?\.) )?_?([A-Z][a-z]+(?:\.\s?[A-Z][a-z]+)?)(?:_?\.|\._)(?=\s{2,}|\s+\S|\s*$)")
# "_Magistrate_: So that is…" / "_Darby:_ God save you." / "_Taig: (At door.)_ God save…"
COLON_LABEL = re.compile(r"^_((?:(?:Mrs?|Dr|St)\.\s)?[A-Z][a-z’']+(?:\s[A-Z][a-z’']+){0,2})(?::_|_:|:(?=\s))")
DIRECTION_LINE = re.compile(r"^(?:\[|_?(?:Enter|Exit|Exeunt|Re-enter|Re-Enter|Manet|Manent|Flourish|Sennet|Alarum|Alarums|Trumpets?|"
                            r"Thunder|Music|Hautboys|They|He|She)\b)")


# A parenthesis that reads as a stage direction: italic, starting in lower case,
# or starting with a typical direction word ("(To him.)", "(Aside.)").
DIRECTION_PAREN = re.compile(r"\((?:_|[a-z]|(?:To|Aside|Exit|Exeunt|Enter|Reads|Reading|Going|Rising|Rises|Sits|Pause|After|"
                             r"Pretending|Looking|Turning|Taking|Giving|Crossing|Laughing|Weeping|Kneeling|Aloud|"
                             r"He|She|They|Both|All)\b)[^)]*\)")


def label_of(line, style):
    """The speaker label at the start of a line and the rest of the line, or (None, line)."""
    s = line.strip()
    m = {"caps": CAPS_LABEL, "title": TITLE_LABEL, "colon": COLON_LABEL}[style].match(s)
    if not m:
        return None, line
    label = m.group(1).strip().rstrip(".")
    # "IN." alone is a speaker (Inesse in A Mad World, My Masters); "IN THE…" is not.
    lone_short = label in SHORT_WORD_LABELS and (m.group(1).endswith(".") or s[m.end(1):m.end(1) + 1] == ".")
    words = label.split()
    first = words[1] if len(words) > 1 and re.fullmatch(r"[A-Z]\.", words[0]) else words[0]  # "C. GIRL"
    if style == "caps" and not lone_short and (first.rstrip(".") in NOT_SPEAKERS
                                               or label.rstrip(".") in NOT_SPEAKERS):
        return None, line
    if style == "colon" and label.upper() in NOT_SPEAKERS:
        return None, line  # "_Scene: A Shed near where a coach stops…_"
    rest = s[m.end():].lstrip()
    rest = re.sub(r"^(?:_?\.|:|--|—)\s*", "", rest)
    return label, rest


def speaker_labels(lines):
    """Labels that recur often enough to be speakers, and the label style the play uses."""
    best = (0, "caps", set())
    for style, minimum in (("caps", 3), ("title", 5), ("colon", 5)):
        counts = collections.Counter(label_of(l, style)[0] for l in lines)
        counts.pop(None, None)
        labels = {k for k, n in counts.items() if n >= minimum}
        total = sum(counts[k] for k in labels)
        if total > best[0]:
            best = (total, style, labels)
    return best[1], best[2]


def strip_editorial(text):
    """Remove footnote references ("[16]"), page numbers ("{203}"), lettered note
    references ("{51a}") and Gutenberg italics markers."""
    text = re.sub(r"\[\d+\]|\{\d+[a-z]?\}", "", text)
    return re.sub(r"\[(Illustration|Footnote|Sidenote)[^\]]*\]", " ", text, flags=re.S)


def speech_pieces(body):
    """Split a play into pieces of continuous spoken text (lists of lines).

    A speech starts at a recurring speaker label. It runs until a blank line,
    the next label or a stage-direction line; if the label stands alone, the
    speech is the next paragraph. Bracketed directions (and parenthesised ones
    in plays that use parentheses for directions) split the speech."""
    lines = strip_editorial(body.replace("\r\n", "\n")).split("\n")
    style, labels = speaker_labels(lines)
    paren_directions = len(DIRECTION_PAREN.findall("\n".join(lines))) >= 5
    speeches, current, waiting = [], None, False
    for line in lines:
        label, rest = label_of(line, style)
        if label in labels:
            if current:
                speeches.append(current)
            current, waiting = [], True
            if rest.strip():
                current.append(rest)
                waiting = False
            continue
        if current is None:
            continue
        if not line.strip():
            if waiting:
                continue          # label alone on its line, speech follows a blank line
            speeches.append(current)
            current = None
            continue
        if DIRECTION_LINE.match(line.strip()) and not current:
            waiting = False
            current.append(line)  # leading direction, removed below
            continue
        if DIRECTION_LINE.match(line.strip()) and line.strip().startswith(("Enter", "Exit", "Exeunt", "Re-enter")):
            speeches.append(current)
            current = None
            continue
        current.append(line)
        waiting = False
    if current:
        speeches.append(current)

    direction = r"\[[^\]]*\]|\[[^\]\n]*$|" + DIRECTION_PAREN.pattern
    if paren_directions:
        direction += r"|\([^)]*\)"
    pieces = []
    for speech in speeches:
        text = "\n".join(l.rstrip() for l in speech)
        # A hyphenated compound broken across lines ("paper-" / "prisons") keeps its hyphen, not a space.
        text = re.sub(r"(?<=[A-Za-z])-\n\s*(?=[a-z])", "-", text)
        for part in re.split(direction, text, flags=re.M):
            # A leading italic direction: "_In a low voice._—Where is she?"
            part = re.sub(r"^\s*_[^_\n]+_\s*[—\-.:]*\s*", "", part)
            plines = [l.strip() for l in part.split("\n") if l.strip()]
            plines = [l for l in plines if not DIRECTION_LINE.match(l) or not l.startswith(("Enter", "Exit", "Exeunt", "Re-enter", "["))]
            if plines:
                pieces.append(plines)
    return pieces, labels


# Speaker labels that are roles, not names. They are not banned.
ROLES = set("""King Queen Prince Princess Duke Duchess Earl Count Countess Lord Lady Sir Cardinal Bishop Pope Emperor
Empress Witch Witches Ghost Clown Fool Nurse Captain Doctor Master Mistress Friar Knight Gentleman Gentlewoman
Servant Servants Officer Officers Soldier Soldiers Sailor Sailors Messenger Page Porter Boy Girl Man Woman Old Young
First Second Third Fourth Fifth Mrs Mr Miss Chorus Abbess Merchant Merchants Jew Turk Priest Mother Father Son
Daughter Wife Husband Widow Maid Parson Judge Clerk Usher Jury Juryman Foreman Sergeant Lieutenant Colonel Major
General Governor Chairman Secretary Butler Footman Parlourmaid Housemaid Cook Landlord Landlady Waiter Postman
Bartender Blacksmith Shepherd Huntsman Murderer Murderers Lords Ladies Attendants Neighbour Neighbours""".split())


def play_names(body, labels, title, author_name, front="", stage_italics=True):
    """Banned names for a play: recurring capitalised words that are not at the
    start of a line or sentence (verse capitalises every line); the words of
    the speaker labels, unless they are roles ("King", "Witch") or mostly used
    in lower case; the full names behind abbreviated labels ("CORB" ->
    Corbaccio); and the names in the cast list before the first scene."""
    text = strip_editorial(body)
    caps, lower = collections.Counter(), collections.Counter()
    for line in text.split("\n"):
        tokens = list(re.finditer(r"[A-Za-zÀ-ɏ]+", line))
        for k, m in enumerate(tokens):
            w = m.group(0)
            if w[0].isupper():
                before = line[:m.start()]
                if k == 0 or re.search(r"[.!?:]['’”\"]?\s*$|^[\s_\[(]*$", before):
                    continue
                caps[w] += 1
            else:
                lower[w] += 1
    names = {w for w, n in caps.items()
             if n >= 3 and lower[w.lower()] < n * 0.2 and w not in ALWAYS_OK_CAPS and len(w) > 1 and not w.isupper()}
    # Early 18th-century printings capitalise most nouns ("a Man that wants Money")
    # but italicise proper names ("_Charles_"). There, the italicised words are the names.
    italic = collections.Counter(re.findall(r"_([A-Z][a-zà-ÿ]+)", text) +
                                 re.findall(r"_[A-Z][a-zà-ÿ]+ ([A-Z][a-zà-ÿ]+)_", text))
    every_cap = collections.Counter(re.findall(r"\b[A-Z][a-zà-ÿ]+\b", text))
    lower_all = collections.Counter(re.findall(r"\b[a-zà-ÿ]+\b", text))
    if len(names) > 150 and sum(italic.values()) >= 50:
        # In a play, stage directions and songs are italic too ("_And so she did_"), so
        # a word that is italic only now and then ("And", "Love") is not a name there: a
        # name is italic at least half the times it is capitalised.
        names = {w for w in italic if w not in ALWAYS_OK_CAPS and w not in ROLES
                 and not (stage_italics and (w.lower() in STOPWORDS or italic[w] * 2 < every_cap[w]))}

    def namelike(word):
        return (word not in ROLES and word not in ALWAYS_OK_CAPS and word.upper() not in NOT_SPEAKERS
                and every_cap[word] > lower_all[word.lower()])

    for label in labels:
        for w in re.findall(r"[A-Za-zÀ-ɏ]+", label):
            w = w.capitalize()
            if len(w) < 3 or w in ROLES or w in ALWAYS_OK_CAPS or w.upper() in NOT_SPEAKERS:
                continue
            if lower[w.lower()] < 3 or namelike(w):
                names.add(w)
            # An abbreviated label stands for the full names that start with it.
            names.update(full for full in every_cap if full.startswith(w) and full != w and namelike(full))
    for w in set(re.findall(r"\b[A-Z][a-zà-ÿ]{2,}\b", front)):
        if every_cap[w] and namelike(w):
            names.add(w)
    for w in set(re.findall(r"\b[A-Z]{3,}\b", front)):
        w = w.capitalize()
        if every_cap[w] and namelike(w):
            names.add(w)
    for w in re.findall(r"[A-Za-zÀ-ɏ]+", title + " " + author_name):
        if len(w) > 3 and w.lower() not in STOPWORDS:
            names.add(w)
            names.add(w.capitalize())
    return names


# Material after the play proper: epilogues (often by another writer), notes,
# appendices and editors' glossaries. Searched for in the last 40% of the text.
PLAY_END = re.compile(r"^\s*(EPILOGUE|Epilogue|THE END|The End|FINIS|Finis|END OF THE PLAY|NOTES|Notes|APPENDIX|GLOSSARY|FOOTNOTES)\b[.:]?\s*$", re.M)


def cut_play_end(text):
    m = PLAY_END.search(text, int(len(text) * 0.6))
    return text[:m.start()] if m else text


def is_play_verse(lines):
    """Dramatic verse capitalises every line and keeps lines short. Some editions
    wrap prose speeches at short widths, so prose fails one test or the other."""
    if len(lines) < 2:
        return False
    capitalised = sum(1 for l in lines if re.match(r"^[“‘\"'(]?[A-Z]", l)) / len(lines)
    return capitalised >= 0.9 and max(len(l) for l in lines) <= 66


# Lines for several speakers ("ALL.", "BOTH.") are not treated as speaker labels,
# so they can run on inside another speech. A passage containing one is skipped.
GROUP_LABEL = re.compile(r"\b(?:ALL|BOTH|OMNES)[.:]")


def play_candidates(pieces, names):
    """Verse: 3-10 whole lines from one piece, starting a sentence at a line
    start and ending a sentence at a line end. Prose: 1-4 whole sentences."""
    for idx, lines in enumerate(pieces):
        if is_play_verse(lines):
            if any("_" in l for l in lines):
                continue  # italic verse: songs and quoted letters
            lines = [l.replace("_", "") for l in lines]
            for i in range(len(lines)):
                if not re.match(r"^[“‘\"']?[A-Z]", lines[i]):
                    continue
                if i > 0 and not re.search(r"[.!?][”’\"]?$", lines[i - 1]):
                    continue
                for j in range(i + VERSE_MIN_LINES, min(i + VERSE_MAX_LINES, len(lines)) + 1):
                    chunk = [re.sub(r"\s+", " ", l) for l in lines[i:j]]
                    flat = " ".join(chunk)
                    if len(flat) > MAX_CHARS:
                        break
                    if not re.search(r"[.!?][”’\"]?$", chunk[-1]):
                        continue
                    if classify(flat, names) and not GROUP_LABEL.search(flat):
                        yield idx, "verse", "\n".join(chunk)
        else:
            para = re.sub(r"\s+", " ", " ".join(lines).replace("_", "")).strip()
            sents = sentences(para)
            for i in range(len(sents)):
                for j in range(i + 1, min(i + 5, len(sents) + 1)):
                    text = " ".join(sents[i:j])
                    if len(text) > MAX_CHARS:
                        break
                    if classify(text, names) and not GROUP_LABEL.search(text):
                        yield idx, "speech", text


# --- Poetry --------------------------------------------------------------------
# A poetry work is a long poem or an original collection. The text is split into
# poems (by their headings) and each poem into stanzas or verse paragraphs (by
# blank lines). An excerpt is one whole stanza of 4-12 lines, or two short
# stanzas together; a longer stanza or verse paragraph gives runs of 4-12 whole
# lines that start just after a sentence ends and end with a sentence. Excerpts
# keep their line breaks; indentation is dropped. Prose (prefaces, arguments,
# notes) is never quoted. Each excerpt records the title of its poem.

POEM_MIN_LINES, POEM_MAX_LINES, POEM_MAX_CHARS, POEM_MIN_CHARS = 4, 12, 500, 100
SENTENCE_STOP = re.compile(r"[.!?][”’\"']?[)]?$")
CLAUSE_STOP = re.compile(r"[.!?;:][”’\"']?[)]?$")
ROMAN = r"(?=[MDCLXVI])M*(?:C[MD]|D?C{0,3})(?:X[CL]|L?X{0,3})(?:I[XV]|V?I{0,3})"
NUMBER_HEADING = re.compile(rf"^(?:{ROMAN}|\d+)\.?$")
ORDINALS = r"FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH"
# "PART I.", "BOOK THE SECOND", "CANTO III", "THE FIRST BOOK", "SECOND SESTIAD": a division of the current poem.
PART_HEADING = re.compile(rf"^(?:(?:THE )?(?:{ORDINALS}) )?(?:PART|BOOK|CANTO|SESTIAD|FYTTE|SECTION|DUAN|ANTIPHONE)S?"
                          rf"(?: (?:THE )?(?:{ROMAN}|\d+|{ORDINALS}))?\.?$", re.I)
# The divisions of a Pindaric ode: "STR. 2", "ANT. 1", "EPODE".
ODE_PART = re.compile(r"^(?:STR|ANT|STROPHE|ANTISTROPHE)\.?(?: ?\d+\.?)?$|^EPODE\.?$", re.I)
# Words of a collection's title that are not names and are not banned.
GENERIC_TITLE_WORDS = set("""Poems Poem Other Songs Song Lyrics Lyric Ballads Ballad Verses Verse Sonnets Sonnet Book
Books Series Second First Third Last Some Together With Collected Selected Lines Pieces Miscellaneous""".split())


# The source line under an epigraph: "--SPENSER.", "—Milton", or a short line set far to the right.
EPIGRAPH_DASH = re.compile(r"(?:--|—)\s*_?[A-Z][A-Za-z'’]*(?:[ .]+[A-Z][A-Za-z'’]*)*_?\.?_?$")


def indent(line):
    return len(line) - len(line.lstrip())


def is_epigraph(raw):
    """A short block ending with its source (another writer's lines, never quoted)."""
    if len(raw) > 6:
        return False
    last = raw[-1].strip()
    if re.match(r"^(?:--|—)\s*_?[A-Z]{3,}\b", last) or EPIGRAPH_DASH.fullmatch(last) \
            or (EPIGRAPH_DASH.search(last) and ("_" in last or re.search(r"(?:--|—)\s*_?[A-Z]{3,}\b[^a-z]*$", last))):
        return True
    return len(raw) >= 2 and indent(raw[-1]) >= indent(raw[0]) + 12 and len(last) <= 45 \
        and bool(re.match(r"^[“‘\"'(]", raw[0].strip()))


def clean_verse_line(line):
    """A verse line without indentation, italics markers or printed line numbers."""
    line = line.replace("_", "").replace("♦", "")  # "♦": a transcriber's mark for a corrected word
    line = re.sub(r"\s{3,}\d+$", "", line.rstrip())
    return re.sub(r"\s+", " ", line).strip()


def is_heading(lines):
    """A poem or section title: 1-3 short lines in capitals."""
    if not 1 <= len(lines) <= 3 or max(len(l) for l in lines) > 70:
        return False
    if len(lines) == 1 and NUMBER_HEADING.match(lines[0].replace(" ", "")):
        return True
    letters = [c for c in "".join(lines) if c.isalpha()]
    return len(letters) >= 1 and sum(c.isupper() for c in letters) / len(letters) >= 0.8


def is_poem_verse(lines):
    """Verse: short lines, or lines that mostly start with a capital. Prose
    (prefaces, notes, arguments) is wrapped at a long, even width."""
    if not lines:
        return False
    lengths = sorted(len(l) for l in lines)
    median = lengths[len(lengths) // 2]
    capitalised = sum(1 for l in lines if re.match(r"^[“‘\"'(]?[A-Z]", l)) / len(lines)
    if len(lines) == 1:
        return len(lines[0]) <= 60
    return median < 52 or (capitalised >= 0.85 and median < 66)


def title_case(heading):
    """'ODE TO A NIGHTINGALE' -> 'Ode to a Nightingale'. Headings already in mixed case are kept."""
    heading = re.sub(r"\s*\[[^\]]*\]\s*$", "", heading)  # "MEMORIAL TO D. C. [Vassar College, 1918]"
    # letter-spaced: "O D E" -> "ODE"; not "WOULDN'T A-WOOING", whose "T A" are a word's end and a word
    heading = re.sub(r"(?<!['’])\b[A-Z](?: [A-Z]\b(?!-))+", lambda m: m.group(0).replace(" ", ""), heading)
    initials = re.search(r"(?:\b[A-Z]\. ?){2,}$", heading.replace("_", "").strip())
    heading = re.sub(r"\s+", " ", heading.replace("_", "")).strip().rstrip(".:;,")
    if initials:
        heading += "."  # initials keep their last full stop: "In Memoriam F. O. S.", "2 A.M."
    heading = re.sub(r"\s*\(audio\)$", "", heading)  # Gutenberg's note that a recording exists
    heading = re.sub(r"\s+([\"”’])$", r"\1", heading)  # '"I AM NOT YOURS "'
    heading = re.sub(rf"^(?:\d+|{ROMAN})\.\s+(?=\S)(?![A-Z]\.)", "", heading)  # "1. THE ARGUMENT OF HIS BOOK", "XIII. ADDRESSED TO HAYDON"; not "M. B."
    letters = [c for c in heading if c.isalpha()]
    small = {"a", "an", "the", "and", "or", "but", "nor", "of", "to", "in", "on", "at", "by", "for", "with",
             "from", "as", "o'er", "into", "upon"}
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.8:
        # Mixed case: words set in capitals for emphasis are lowered ("On the Death of the Rev. Mr.
        # GEORGE WHITEFIELD" -> "... George Whitefield"); Roman numerals and initials stay.
        return re.sub(r"(?<![\w'’])(?![MDCLXVI]+\b)([A-Z])([A-Z]+)\b",
                      lambda m: m.group(0).lower() if m.start() and m.group(0).lower() in small
                      else m.group(1) + m.group(2).lower(), heading)
    words = []
    for k, w in enumerate(heading.split(" ")):
        if re.fullmatch(ROMAN + r"[.,:;]?", w) or re.fullmatch(r"[(“‘\"']?(?:[A-Z]\.){2,}[)”’\"',]?", w):
            words.append(w)  # "XIII.", "P.M."
        elif k > 0 and w.lower().rstrip(",;:") in small and words[-1].lower() != "or," and not words[-1].endswith(":") \
                and not re.search(r"[A-Za-z]{4,}\.$", words[-1]):  # "Harvest Home. To the Right Honourable", not "Mr. of"
            words.append(w.lower())
        else:
            # Capitals after opening punctuation and hyphens, not after an apostrophe: "Girl's", "“I"
            words.append(re.sub(r"(?:^[(“‘\"']*|(?<=-)|(?<=^[Ll]['’]))[A-Za-zÀ-ɏ]+", lambda m: m.group(0)[:-len(m.group(0).lstrip("(“‘\"'"))]
                                + m.group(0).lstrip("(“‘\"'").capitalize(), w.lower()))
    return " ".join(words)


def roman_to_int(numeral):
    """'XVIII' -> 18; an arabic number is returned unchanged."""
    if numeral.isdigit():
        return int(numeral)
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for k, ch in enumerate(numeral):
        v = values[ch]
        total += -v if k + 1 < len(numeral) and values[numeral[k + 1]] > v else v
    return total


def first_line_title(stanzas):
    line = stanzas[0][0] if stanzas and stanzas[0] else ""
    return re.sub(r"[\s,;:.!?—\-]+$", "", line)


def split_poems(body, mode):
    """Return [(poem_title or None, [stanza lines, ...]), ...].

    mode: "single" - the work is one poem (book and canto headings are dropped);
          "firstline" - every poem is known by its first line;
          "sonnet" - numbered headings are sonnets ("Sonnet 18");
          "re:REGEX" - blocks matching REGEX are poem titles (group 1 if any; matched
                       against the block's lines as printed, italics and line breaks kept);
                       other headings are only breaks;
          "sub" - as "", but a heading straight after a title is its subtitle;
          "" - capitalised headings are poem titles (the last of several in a row).
    Flags after "+": "col0" - lines set flush left above indented verse are
          titles; "wrap" - lines indented deeper than a stanza's first line
          continue the line above (long lines wrapped by the edition); "wraplc" - the same,
          only for deeper lines that start in lower case or are a word or two after a full
          line (where verse itself indents some lines); "wrap2" - as "wraplc", for
          editions that indent the continuation only two spaces; "apparatus" - a
          block opening with "[" starts an editor's textual notes, which run to the
          next title set flush left (needs a "re:" mode); "stars" - a row of asterisks
          between poems starts a new poem, known by its first line (straight after a
          title it is only an ornament). Without "stars" such a row is only a break;
          "rules" - the same for a row of five or more hyphens ("----------"), and a
          heading ending "Songs", "Rhymes", "Jingles" or "Verses" ("GARDEN SONGS.") is a
          section heading, whose poems go by their first lines;
          "capsub" - a capitalised line set flush left with indented lines below it
          in the same block is a title and its subtitle (the subtitle is not shown);
          "numparts" - "II. OUTSIDE CHURCH" under a titled poem is its second part;
          "speakers" - a heading used three times or more in the work ("BRIDE",
          "GHOST") names a speaker in the current poem, not a new poem; "lead" - a
          short block straight after a title that ends without punctuation ("felled
          1879", "to a young child") is a subtitle or dedication, not verse;
          "joinlong" - a line starting in lower case after a long line continues it
          (long lines wrapped by the edition with no indent); "center" - titles are
          centred, so a line in capitals at the verse margin is verse, not a heading
          (a sung refrain); "runon" - sentences run on across stanza breaks, so an
          excerpt may cross a break (the break is kept); "longverse" - a block whose
          lines all start with a capital and run to 90 characters at most is verse
          (long-line couplets); "headline" - a line in capitals at the top of a
          block of verse, with no blank line below it, is the poem's title. Number-only headings are
          parts of the current poem if it starts with part 1; otherwise each
          is a separate untitled poem, known by its first line."""
    # Only known flags at the very end count: a "re:" pattern may itself contain "+".
    m = re.match(r"^(.*?)((?:\+(?:col0|wraplc|wrap2|wrap|apparatus|stars|rules|capsub|numparts|speakers|lead|joinlong|center|runon|longverse|headline))*)$", mode, re.S)
    mode, flags = m.group(1), set(filter(None, m.group(2).split("+")))
    blocks, col0, raws, lowcaps = [], set(), {}, set()
    title_re = re.compile(mode[3:]) if mode.startswith("re:") else None
    in_apparatus, rejoined = False, set()
    body = re.sub(r"\[(?:Picture|Decoration)[^\]]*\]", " ", strip_editorial(body.replace("\r\n", "\n")))
    body = re.sub(r"(?<=\S)\[(?:[A-Z]|\*)\]", "", body)  # note references: "thyrse[C]", "Knight[*]"
    for block in re.split(r"\n\s*\n", body):
        raw = [l for l in block.split("\n") if l.strip()]
        if not raw:
            continue
        if "apparatus" in flags:
            # Textual notes after each poem: variant readings, some of them verse.
            if raw[0].lstrip().startswith("["):
                in_apparatus = True
            elif in_apparatus and len(raw) <= 3 and indent(raw[0]) == 0 and title_re.fullmatch("\n".join(r.strip() for r in raw)):
                in_apparatus = False
            if in_apparatus:
                blocks.append(None)
                continue
        if "joinlong" in flags:
            joined = [raw[0]]
            for r in raw[1:]:
                if len(joined[-1].rstrip()) >= 60 and r.strip()[:1].islower():
                    joined[-1] = joined[-1].rstrip() + " " + r.strip()
                else:
                    joined.append(r)
            if len(joined) < len(raw):
                rejoined.add(len(blocks))
            raw = joined
        if "wrap" in flags or "wraplc" in flags or "wrap2" in flags:
            # Long lines wrapped onto a deeper indent continue the line above.
            joined = [raw[0]]
            deeper = 2 if "wrap2" in flags else 3
            for r in raw[1:]:
                if indent(r) >= indent(raw[0]) + deeper and ("wrap" in flags or r.strip()[:1].islower()
                                                         or (len(r.strip()) <= 12 and len(joined[-1].rstrip()) >= 66)):
                    joined[-1] = joined[-1].rstrip() + " " + r.strip()
                else:
                    joined.append(r)
            if len(joined) < len(raw):
                rejoined.add(len(blocks))  # verse with long lines, whatever their length
            raw = joined
        lines = [clean_verse_line(l) for l in raw]
        if not any(lines):
            blocks.append(None)  # only a printed number ("          1887" reads as a line number)
            continue
        capsub = False
        paren = next((i for i, l in enumerate(lines) if l.startswith("(")), None)
        if paren and not mode.startswith("re:") and len(lines) <= 4 and is_heading(lines[:paren]) \
                and re.fullmatch(r"\(.*\)[.:]?", " ".join(lines[paren:])):
            lines, raw = lines[:paren], raw[:paren]  # "EMBARCATION" above "(Southampton Docks: October, 1899)"
        if "capsub" in flags and 1 < len(raw) <= 5 and indent(raw[0]) == 0 and is_heading(lines[:1]) \
                and all(indent(r) >= 2 for r in raw[1:]):
            lines, raw = [lines[0].rstrip(",.;:")], raw[:1]  # "_LINES_," above "Composed at Grasmere..."
            capsub = True
        glossed = [r for r in raw if re.match(r"^\s*_[^_]+_,\s", r)]
        gloss = not capsub and raw[0] in glossed and (len(raw) <= 2 or len(glossed) * 2 >= len(raw) or not is_poem_verse(lines))
        if len(raw) == 1 and indent(raw[0]) >= 25 and not mode.startswith("re:") and not is_heading(lines):
            blocks.append(None)  # a right-set note below a poem: "Published in 'The Trumpet-Major,' 1880"
            continue
        if (lines[0].startswith("[") and lines[-1].endswith("]")) or gloss \
                or re.match(r"^\[[\w:.]+\]", lines[0]):
            blocks.append(None)  # an editor's note or gloss ("_Hock-cart_, the last cart from the harvest-field.")
            continue
        if re.fullmatch(r"(?:\*\s*){3,}", "".join(raw).strip()):
            blocks.append("stars" if "stars" in flags else None)  # a row of asterisks
            continue
        if "rules" in flags and re.fullmatch(r"-{5,}", "".join(raw).strip()):
            blocks.append("stars")  # a row of hyphens between poems: as "stars"
            continue
        if is_epigraph(raw):
            # An epigraph (usually another writer's lines) and its source: never quoted.
            if len(raw) == 1 and blocks:
                blocks[-1] = None
            blocks.append(None)
            continue
        if len(lines) > 3 and NUMBER_HEADING.match(lines[0]):
            blocks.append([lines[0]])  # a number with no blank line before its poem
            lines, raw = lines[1:], raw[1:]
        if "headline" in flags and len(lines) > 3 and is_heading(lines[:1]) and not is_heading(lines[1:2]):
            blocks.append([lines[0]])  # a title with no blank line before its poem ("LEDA")
            lines, raw = lines[1:], raw[1:]
        if is_heading(lines):
            # Letter-spaced titles ("O N  V I R T U E."): letters one space apart, words two.
            lines = [" ".join(w.replace(" ", "") for w in re.split(r"\s{2,}", r.strip()))
                     if re.fullmatch(r"(?:\S {1,3})+\S[.,:;]?", r.strip()) and "  " in r.strip() else l for l, r in zip(lines, raw)]
        raws[len(blocks)] = "\n".join(r.strip() for r in raw)  # as printed, for custom title patterns
        if "center" in flags and indent(raw[0]) < 12:
            lowcaps.add(len(blocks))  # titles are centred: a line in capitals at the verse margin is verse ("EVERYBODY")
        if "col0" in flags and len(raw) <= 2 and all(indent(r) == 0 and len(r) <= 70 for r in raw) \
                and not NUMBER_HEADING.match(" ".join(lines).replace(" ", "")) \
                and not re.fullmatch(r"\(.*\)[.:]?", " ".join(lines)):  # "(For Roberta)" is a dedication
            col0.add(len(blocks))  # a title set flush left above indented verse
        blocks.append(lines)
    # An epigraph whose source stands alone below it, as a heading would: title, "quoted lines", "CHAUCER."
    for k in range(2, len(blocks)):
        a, q, src = blocks[k - 2], blocks[k - 1], blocks[k]
        if a and q and src and is_heading(a) and re.match(r"^[“‘\"']", q[0]) and len(q) <= 8 \
                and len(src) == 1 and is_heading(src) and len(src[0].split()) <= 4 \
                and not NUMBER_HEADING.match(src[0].replace(" ", "")):
            blocks[k - 1] = blocks[k] = None
    poems, title, untitled, parts, stanzas = [], None, False, False, []
    custom, heading_text = None, ""
    subtitles = mode == "sub"
    if subtitles:
        mode = ""
    if mode.startswith("re:"):
        # Poems titled in their own style, e.g. "re:_(.+?)\.?_" for italic titles.
        custom, mode = re.compile(mode[3:]), ""

    def flush():
        nonlocal stanzas
        if any(stanzas):
            # Editions often set a poem's first word in capitals: "I CAUGHT this morning".
            first = next(st for st in stanzas if st)
            m = re.match(r"^([“‘\"'(]?(?:[AIO] )?)([A-Z][A-Z’']+)(?=[\s,;:!?.—-])(.*)$", first[0])
            if m and (re.search(r"[a-z]", m.group(3)) or not m.group(3).strip(" !?.,;:—-")):  # or one word: "HOLLOA!"
                # "I HAVE" -> "I have", "A BUGLER" -> "A bugler", but "O LORD" -> "O Lord"
                word = m.group(2).lower() if m.group(1)[-2:] in ("I ", "A ") else m.group(2).capitalize()
                first[0] = m.group(1) + word + m.group(3)
            name = title
            if mode == "single":
                name = None
            elif mode == "firstline" or untitled or name is None:
                name = first_line_title([st for st in stanzas if st])
            poems.append((name, stanzas))
        stanzas = []

    def new_title(text):
        nonlocal title, untitled, parts
        if title and re.fullmatch(r"(?:l['’])?envo[iy]\.?", title_case(text), re.I):
            stanzas.append(None)  # a ballade's envoy belongs to the ballade
            return
        if title and re.fullmatch(r"(?:the )?moral\.?", title_case(text), re.I):
            stanzas.append(None)  # "THE MORAL." of a fable belongs to the fable
            return
        flush()
        title, untitled, parts = title_case(text), False, False
        if title.lower() in ("another", "the same", "another on the same", "the same continued"):
            title = None  # "ANOTHER." - a second poem on the last title: known by its first line
        elif all(w.capitalize() in GENERIC_TITLE_WORDS or w.lower() in ("of", "and", "the", "in", "by")
                 or re.fullmatch(ROMAN, w) for w in re.findall(r"[A-Za-z]+", title)):
            title = None  # a section heading such as "POEMS." or "SONNETS": poems below go by first line
        elif "rules" in flags and title.split()[-1] in ("Songs", "Rhymes", "Jingles", "Verses"):
            title = None  # "GARDEN SONGS.": in a book of short pieces between rules, a section heading

    title_italic = False
    heading_count = collections.Counter(
        " ".join(b).upper().strip(" .") for b in blocks if isinstance(b, list) and is_heading(b))
    for k, lines in enumerate(blocks):
        if lines is None:
            stanzas.append(None)
            continue
        if lines == "stars":
            if any(stanzas):
                flush()               # an untitled poem follows
                untitled = True
            continue
        if k in col0:
            after_number = k > 0 and isinstance(blocks[k - 1], list) \
                and NUMBER_HEADING.match(" ".join(blocks[k - 1]).replace(" ", ""))
            italic = bool(re.fullmatch(r"_[^_]+_", raws.get(k, "")))
            if title and not untitled and ((italic and not title_italic) or (parts and after_number)):
                parts = True          # "_First Girl_" under a roman title, or "I" above "The World without Imagination": a part
                stanzas.append(None)
                continue
            if title and not untitled and not any(stanzas) and k - 1 in col0 and re.match(r"For ", " ".join(lines)):
                stanzas.append(None)  # "_Tableau_" over "_For Donald Duff_": a dedication
                continue
            new_title(" ".join(lines))
            title_italic = italic     # where titles are italic themselves, an italic line is the next title
            continue
        m = custom.fullmatch(raws.get(k, "")) if custom and len(lines) <= 4 else None
        if m:
            new_title(m.group(1) if m.groups() else m.group(0))
            continue
        if title and not any(stanzas) and len(lines) <= 2 and re.fullmatch(r"\(.*\)[.:]?", " ".join(lines)):
            stanzas.append(None)  # "(TRIOLET)", "(1803)": a note below the title
            continue
        if not is_heading(lines) or k in lowcaps:
            pass
        elif "speakers" in flags and title and heading_count[" ".join(lines).upper().strip(" .")] >= 3 \
                and not NUMBER_HEADING.match(" ".join(lines).replace(" ", "")) \
                and not GENERIC_TITLE_WORDS.issuperset(w.capitalize() for w in re.findall(r"[A-Za-z]+", " ".join(lines))):
            stanzas.append(None)  # a speaker's name: a break in the current poem
            continue
        elif custom:
            if NUMBER_HEADING.match(" ".join(lines).replace(" ", "")) and (title is None or untitled) and any(stanzas):
                flush()               # numbered sonnets under a heading such as "Sonnets": each known by its first line
                untitled = True
                continue
            stanzas.append(None)  # with custom titles, other headings (sections, speakers) are breaks
            continue
        elif re.match(r"^(?:FOOT)?NOTES?[.:]?$", " ".join(lines), re.I):
            stanzas.append(None)  # a notes heading: its notes are prose or bracketed, never quoted
            continue
        elif mode == "single":
            if not NUMBER_HEADING.match(" ".join(lines).replace(" ", "")):
                stanzas.append(None)  # book or canto heading: a break; a stanza number is skipped
            continue
        elif title and not untitled and (PART_HEADING.match(" ".join(lines)) or ODE_PART.match(" ".join(lines))
                or ("numparts" in flags and (m := re.match(rf"^({ROMAN})\.?\s+[A-Za-z]", " ".join(lines)))
                    and roman_to_int(m.group(1)) > 1) or PART_HEADING.match(
                re.sub(rf"^{re.escape(title)}\.?\s+", "", title_case(" ".join(lines)), flags=re.I))):
            # "PART II." or "MAUD PART II": a division of the current poem
            parts = True              # "PART II." of the current titled poem
            stanzas.append(None)
            continue
        elif NUMBER_HEADING.match(" ".join(lines).replace(" ", "")):
            n = roman_to_int(" ".join(lines).replace(" ", "").rstrip("."))
            if mode == "sonnet":
                new_title(f"Sonnet {n}")
                title = f"Sonnet {n}"
            elif mode != "firstline" and (parts or (n in (1, 2) and title and not untitled and (n == 1 or any(stanzas)))):
                # "II" with no "I" above it still continues a titled poem (H.D.'s "Hermes of the Ways")
                parts = True          # "I.", "II." ... parts of the current titled poem
            else:
                flush()               # a numbered poem without a title: known by its first line
                untitled = True
            continue
        else:
            text = " ".join(lines)
            if subtitles and title and not untitled and not any(stanzas):
                # A heading straight after the title: "OR, THE POT OF BASIL." continues it;
                # "A STORY FROM BOCCACCIO." is a subtitle and is not shown.
                if re.search(r"[;,]$|\bOR$", heading_text, re.I) or re.match(r"^OR\b", text, re.I):
                    heading_text = heading_text + " " + text
                    title = title_case(heading_text)
                continue
            heading_text = text
            new_title(text)
            continue
        if "lead" in flags and title and not any(stanzas) and len(lines) <= 6 and re.search(r"[\w)]$", lines[-1]):
            stanzas.append(None)  # "Foundered March 24. 1878": a subtitle below the title
            continue
        longverse = "longverse" in flags and all(re.match(r"^[“‘\"'(]?[A-Z]", l) for l in lines) \
            and max(len(l) for l in lines) <= 90
        if is_poem_verse(lines) or "wrap" in flags or k in rejoined or longverse:  # rejoined long lines are verse however long
            stanzas.append(lines)
        else:
            stanzas.append(None)  # prose: never quoted, and breaks any run of verse
    flush()
    if "runon" in flags:
        # Sentences run on across stanza breaks: a poem's stanzas become one run with ""
        # at each break, so an excerpt may cross a break and still shows it.
        merged = []
        for name, sts in poems:
            out, cur = [], []
            for st in sts:
                if st is None:
                    if cur:
                        out.append(cur)
                        cur = []
                    out.append(None)
                else:
                    cur = cur + ([""] if cur else []) + st
            if cur:
                out.append(cur)
            merged.append((name, out))
        poems = merged
    return poems


def verse_ok(lines, names):
    flat = " ".join(lines)
    if not (POEM_MIN_CHARS <= len(flat) and len("\n".join(lines)) <= POEM_MAX_CHARS):
        return False
    if not re.match(r"^[“‘\"'(]?[A-Za-z]", lines[0]) or not SENTENCE_STOP.search(lines[-1]):
        return False
    if DEBRIS.search(flat) or SLURS.search(flat) or TITLED_NAME.search(flat):
        return False
    if any(re.match(r"^[A-Z][A-Z]+\.\s", l) for l in lines):
        return False  # a speaker's label in a dialogue poem ("THE. Lewdly complainest...")
    if names.pattern is not None and names.pattern.search(flat):
        return False
    words = re.findall(r"[A-Za-zÀ-ɏ]+", flat)
    if sum(w.lower() in STOPWORDS for w in words) / max(1, len(words)) < 0.2:
        return False
    return not QUOTE_MARKS.search(flat) or quotes_balanced("\n".join(lines))


def poem_candidates(poems, names):
    """Yield (line position, "verse", text, poem title) over the whole work.

    Positions count lines (a prose block or break counts as one), so a long poem in
    a few long verse paragraphs still spreads its excerpts over its whole length."""
    pos = 0
    for title, stanzas in poems:
        for k, st in enumerate(stanzas):
            idx = pos
            pos += len(st) if st else 1
            if st is None:
                continue
            prev = stanzas[k - 1] if k > 0 else None
            starts_clean = prev is None or CLAUSE_STOP.search(prev[-1])
            if len(st) <= POEM_MAX_LINES:
                if starts_clean:
                    if len(st) >= POEM_MIN_LINES and verse_ok(st, names):
                        yield idx, "verse", "\n".join(st), title
                    nxt = stanzas[k + 1] if k + 1 < len(stanzas) else None
                    # Two stanzas together only when one of them is too short to use alone.
                    if nxt and min(len(st), len(nxt)) >= 2 and min(len(st), len(nxt)) < POEM_MIN_LINES and len(st) + len(nxt) <= POEM_MAX_LINES \
                            and verse_ok(st + nxt, names):
                        yield idx, "verse", "\n".join(st) + "\n\n" + "\n".join(nxt), title
                continue
            for i in range(len(st)):
                if i == 0 and not starts_clean or st[i] == "":
                    continue
                if i > 0 and not SENTENCE_STOP.search(next((l for l in reversed(st[:i]) if l), "")):
                    continue  # ("" marks a stanza break inside a run: "+runon")
                for j in range(i + POEM_MIN_LINES, min(i + POEM_MAX_LINES, len(st)) + 1):
                    if len("\n".join(st[i:j])) > POEM_MAX_CHARS:
                        break
                    if st[j - 1] == "" or sum(1 for l in st[i:j] if l) < POEM_MIN_LINES:
                        continue
                    if verse_ok(st[i:j], names):
                        yield idx + i, "verse", "\n".join(st[i:j]), title


def poetry_names(text, title, author_name):
    """Names for a poetry work: as for plays (verse capitalises every line), and
    the words of the work's title, except generic ones such as "Poems"."""
    names = play_names(text, set(), "", author_name, stage_italics=False)
    for w in re.findall(r"[A-Za-zÀ-ɏ]+", title):
        if len(w) > 3 and w.lower() not in STOPWORDS and w.capitalize() not in GENERIC_TITLE_WORDS:
            names.add(w)
            names.add(w.capitalize())
    names -= VERSE_OK_CAPS
    return names


# Capitalised mid-line in verse without being names: divine pronouns and personifications.
VERSE_OK_CAPS = set("""Thou Thee Thy Thine He Him His Ye You Your Who Whose Whom""".split())


def excerpt_id(title, text):
    """Stable ID for an excerpt: the same work and text always give the same ID."""
    return "x" + hashlib.sha1(f"{title}\n{text}".encode("utf-8")).hexdigest()[:10]


def load_dropped():
    """IDs of excerpts marked "drop" in the drop list (build/review.csv, if present)."""
    path = here / "review.csv"
    if not path.exists():
        return set()
    return {r["excerpt_id"] for r in csv.DictReader(open(path, encoding="utf-8")) if r["decision"] == "drop"}


def choose(paras, cands, form=None):
    """Best candidate per slice. In prose works every third slice prefers dialogue
    (up to MAX_DIALOGUE); in plays every passage is speech, so each slice simply
    takes its best verse or prose passage. In poetry a passage near the end of one
    slice can run into the next, so a verse or speech passage is skipped if its lines
    overlap a passage already chosen (see span())."""
    slices = collections.defaultdict(lambda: collections.defaultdict(list))
    for idx, kind, t in cands:
        slices[idx * EXCERPTS_PER_WORK // len(paras)][kind].append((idx, t))
    chosen, dialogue, used = [], 0, []
    free = lambda sp: all(sp[1] < a or sp[0] > b for a, b in used)
    for s in sorted(slices):
        pools = {k: [t for _, t in v] for k, v in slices[s].items()}
        lined = [(k, idx, t) for k in ("verse", "speech") for idx, t in slices[s].get(k, [])
                 if free(span(k, idx, t, form))]
        if lined:
            k, idx, t = max(lined, key=lambda c: style_score(c[2]))
            used.append(span(k, idx, t, form))
            chosen.append((k, t))
        elif slices[s].get("verse") or slices[s].get("speech"):
            continue  # every verse passage here overlaps one already chosen
        elif s % 3 == 1 and dialogue < MAX_DIALOGUE and pools.get("dialogue"):
            chosen.append(("dialogue", max(pools["dialogue"], key=style_score)))
            dialogue += 1
        elif pools.get("narration"):
            chosen.append(("narration", max(pools["narration"], key=style_score)))
    return chosen[:EXCERPTS_PER_WORK]


def shingles(text):
    """Runs of six words, to spot a passage that repeats another."""
    w = re.findall(r"[a-z']+", text.lower())
    return {" ".join(w[i:i + 6]) for i in range(len(w) - 5)}


def span(kind, idx, text, form):
    """Positions an excerpt covers: lines in poetry, otherwise its paragraph or speech."""
    return (idx, idx + text.count("\n")) if form == "poetry" else (idx, idx)


def top_up(r, m):
    """Up to m more excerpts for one work, none overlapping the work's chosen ones or
    each other. The work is cut into m equal slices and each takes its best unused
    passage, so the extra excerpts are spread over the whole work too; a slice with
    nothing left is filled afterwards from the best passages anywhere in the work.
    Dialogue stays at most a third of the work's excerpts, as in choose()."""
    form = r["work"].get("form")
    texts = {t for _, t in r["chosen"]}
    used = []
    for idx, kind, t in r["cands"]:
        if t in texts:
            used.append(span(kind, idx, t, form))
    free = lambda sp: all(sp[1] < a or sp[0] > b for a, b in used)
    seen = [shingles(t) for t in texts]
    # A passage repeated in the work (a refrain, a stanza that returns) is not used twice.
    fresh = lambda t: all(len(shingles(t) & s) <= 0.3 * min(len(shingles(t)), len(s)) for s in seen if s)
    pool = sorted(((style_score(t), idx, kind, t) for idx, kind, t in r["cands"] if t not in texts),
                  key=lambda c: (-c[0], c[1], c[3]))
    dialogue = sum(1 for kind, _ in r["chosen"] if kind == "dialogue")
    max_dialogue = (len(r["chosen"]) + m) // 3
    extra = []

    def take(ok):
        nonlocal dialogue
        for c in pool:
            _, idx, kind, t = c
            sp = span(kind, idx, t, form)
            if ok(idx) and free(sp) and (kind != "dialogue" or dialogue < max_dialogue) and fresh(t):
                used.append(sp)
                seen.append(shingles(t))
                pool.remove(c)
                extra.append((kind, t))
                dialogue += kind == "dialogue"
                return True
        return False

    missed = 0
    for s in range(m):
        if not take(lambda idx: idx * m // max(1, r["npos"]) == s):
            missed += 1
    for _ in range(missed):
        if not take(lambda idx: True):
            break
    return extra


def top_up_author(recs):
    """Give an author with fewer than AUTHOR_MIN excerpts more from its works' unused
    passages: one at a time to the work with the fewest excerpts so far, until the
    author reaches AUTHOR_MIN or no work has a usable passage left. The excerpts
    chosen by choose() are kept unchanged."""
    short = AUTHOR_MIN - sum(len(r["chosen"]) for r in recs)
    alloc = {id(r): 0 for r in recs}
    open_ = list(recs)
    while short > 0 and open_:
        r = min(open_, key=lambda r: (len(r["chosen"]) + alloc[id(r)], recs.index(r)))
        if len(top_up(r, alloc[id(r)] + 1)) > alloc[id(r)]:
            alloc[id(r)] += 1
            short -= 1
        else:
            open_.remove(r)
    for r in recs:
        r["extra"] = top_up(r, alloc[id(r)]) if alloc[id(r)] else []


def load_banned_names():
    """Extra banned names per work (build/banned_names.csv, if present): names the
    automatic filter misses, such as names used only once or set at the start of a
    verse line. Keyed by (author_key, title); names are separated by semicolons."""
    path = here / "banned_names.csv"
    if not path.exists():
        return {}
    extra = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        extra.setdefault((r["author_key"], r["title"]), set()).update(
            n.strip() for n in r["names"].split(";") if n.strip())
    return extra


class Names(set):
    """The banned names for one work, plus a compiled pattern to find them."""
    def __init__(self, names):
        super().__init__(names)
        self.pattern = name_pattern(self)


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

    errors, records = [], []
    dropped = load_dropped()
    banned = load_banned_names()
    unknown = set(banned) - {(w["author_key"], w["title"]) for w in works}
    if unknown:
        raise SystemExit(f"banned_names.csv names works not in works.csv: {sorted(unknown)}")
    for n, w in enumerate(works):
        a = authors[w["author_key"]]
        extra = banned.get((w["author_key"], w["title"]), set())
        poem_of = {}
        text = ""
        try:
            # Multi-file works give one start marker per file, separated by " || ".
            starts = (w.get("start_marker") or "").split(" || ")
            for k, pg_id in enumerate(w["pg_ids"].split()):
                marker = starts[k] if k < len(starts) else ""
                text += cut_body(source_body(pg_id), marker, w.get("end_marker")) + "\n\n"
            text = exclude_sections(text, w.get("exclude") or "")
        except ValueError as err:
            errors.append(f"{w['title']}: {err}")
            continue
        if w.get("form") == "play":
            text = cut_play_end(text)
            paras, labels = speech_pieces(text)
            full = source_body(w["pg_ids"].split()[0])
            front = full[:full.find(w["start_marker"])] if w.get("start_marker") else ""
            names = Names(play_names(text, labels, w["title"], a["display_name"], front) | extra)
            found = play_candidates(paras, names)
        elif w.get("form") == "poetry":
            poems = split_poems(text, w.get("poems") or "")
            paras = [st for _, sts in poems for st in sts]
            positions = sum(len(st) if st else 1 for st in paras)  # poem_candidates counts lines
            names = Names(poetry_names(text, w["title"], a["display_name"]) | extra)
            found = []
            for idx, kind, t, poem in poem_candidates(poems, names):
                poem_of[t] = poem
                found.append((idx, kind, t))
        else:
            paras = list(paragraphs(text))
            names = Names(banned_words(paras, w["title"], a["display_name"], text) | extra)
            found = candidates(paras, names)
            if w.get("form") == "essay":
                # Essays quote other writers; a passage with any quotation marks is never used,
                # nor any passage from a paragraph that opens with one: a long quotation can
                # run over several paragraphs with the marks only at their starts.
                quoted = {idx for idx, para in enumerate(paras) if re.match(r"\s*[\"“‘]", para)}
                found = [(idx, kind, t) for idx, kind, t in found
                         if kind == "narration" and not QUOTE_MARKS.search(t) and idx not in quoted]
        cands = [(idx, kind, t) for idx, kind, t in found if excerpt_id(w["title"], t) not in dropped]
        if not paras:
            errors.append(f"{w['title']}: no text found")
            continue
        npos = positions if w.get("form") == "poetry" else len(paras)
        chosen = choose(range(npos), cands, w.get("form"))
        work_id = f"w{n + 1}"
        out_works.append({"id": work_id, "author_id": a["author_id"], "title": w["title"],
                          "published": w["pub_display"], "note": w["pub_note"], "form": w.get("form") or "novel",
                          # The year the text was written, for choosing wrong answers of its time: the
                          # `written` column where set (works published long after they were written),
                          # else the first year of `pub_display` ("1711–12" -> 1711, "c. 1592" -> 1592).
                          "written": int(w.get("written") or re.search(r"\d{4}", w["pub_display"]).group(0)),
                          # Empty for a text not on Gutenberg: the answer card then has no link.
                          "gutenberg_ids": [i for i in w["pg_ids"].split() if i.isdigit()]})
        records.append({"work": w, "work_id": work_id, "npos": npos, "cands": cands,
                        "chosen": chosen, "poem_of": poem_of, "extra": []})

    # Authors with fewer than AUTHOR_MIN excerpts get more from their works' unused passages.
    by_author = collections.defaultdict(list)
    for r in records:
        by_author[r["work"]["author_key"]].append(r)
    for recs in by_author.values():
        top_up_author(recs)

    for r in records:
        w, chosen = r["work"], r["chosen"] + r["extra"]
        for kind, t in chosen:
            ex = {"id": excerpt_id(w["title"], t), "work_id": r["work_id"], "kind": kind, "text": t}
            if r["poem_of"].get(t):
                ex["poem"] = r["poem_of"][t]
            out_excerpts.append(ex)
        report.append((w["title"], r["npos"], len(r["cands"]), len(r["chosen"]), len(r["extra"]),
                       sum(1 for kind, _ in chosen if kind in ("dialogue", "verse"))))

    data = {"authors": out_authors, "works": out_works, "excerpts": out_excerpts}
    # Written as a script so the site also works when opened straight from disk (file://).
    dest = root / "docs" / "data" / "quiz.js"
    dest.write_text("window.QUIZ_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    for title, p, c, k, x, d in report:
        flag = "  <-- few excerpts" if k < EXCERPTS_PER_WORK else ""
        extra = f" +{x:2} top-up" if x else ""
        print(f"{title[:40]:40} pieces {p:5}  candidates {c:6}  kept {k:2}{extra} (dialogue/verse {d}){flag}")
    names_by_id = {a["id"]: a["name"] for a in out_authors}
    author_of = {w["id"]: w["author_id"] for w in out_works}
    per_author = collections.Counter(author_of[e["work_id"]] for e in out_excerpts)
    for aid, name in names_by_id.items():
        if per_author[aid] < AUTHOR_MIN:
            print(f"SHORT {name}: {per_author[aid]} excerpts (fewer than {AUTHOR_MIN}; its works have no more usable passages)")
    for e in errors:
        print("ERROR", e)
    if errors:
        raise SystemExit(f"{len(errors)} works failed; quiz.json written without them")
    n_dialogue = sum(1 for e in out_excerpts if e["kind"] == "dialogue")
    if dropped:
        print(f"{len(dropped)} excerpts excluded by the drop list (build/review.csv)")
    print(f"\n{len(out_authors)} authors, {len(out_works)} works, {len(out_excerpts)} excerpts "
          f"({n_dialogue} with dialogue) -> {dest}")
    # New data means a new site version: re-stamp the file links and version.json.
    print(f"site version {stamp_version.write()}")


if __name__ == "__main__":
    main()
