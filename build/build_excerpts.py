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

Excerpts marked "drop" in build/review.csv (written by import_review.py from
the review workbook) are never chosen; their slice uses its next-best passage.
Each excerpt's ID is derived from its work and text, so it stays the same
across rebuilds and review decisions keep pointing at the right passage.

The excerpt text is verbatim from the Gutenberg edition except for whitespace
normalisation and removal of the underscores Gutenberg uses to mark italics.
"""
import collections, csv, hashlib, json, pathlib, re, unicodedata

EXCERPTS_PER_WORK = 25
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


def banned_words(paras, title, author_name):
    """Capitalised words that are names: they appear capitalised mid-sentence
    at least 3 times and rarely appear in lower case."""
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
# "Mr. Darcy", "Miss Bates": a courtesy title followed by any capitalised word.
TITLED_NAME = re.compile(r"\b(Mr|Mrs|Miss|Dr|Sir|Lady|Lord|Captain|Capt|Colonel|Col|Mme|Madame|Mlle|Monsieur)\.?\s+[A-Z]")


def quotes_balanced(text):
    """True if every quotation in text opens and closes inside it, in order.
    Curly double quotes must nest properly; straight double quotes must pair up.
    A curly single quote opens after whitespace or a dash, and a ’ closes only
    while a single quotation is open; otherwise ’ is an apostrophe."""
    if text.count('"') % 2:
        return False
    depth_double = depth_single = 0
    for i, ch in enumerate(text):
        if ch == "“":
            depth_double += 1
        elif ch == "”":
            depth_double -= 1
            if depth_double < 0:
                return False
        elif ch == "‘" and (i == 0 or text[i - 1] in " —(“"):
            depth_single += 1
        elif ch == "’" and depth_single and (i + 1 == len(text) or not text[i + 1].isalpha()):
            depth_single -= 1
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
COURTESY = r"(?:Mrs|Mr|Sir|Lady|Lord|Dr|St|Don|Dona|Doña|Monsieur|Madame)\.?\s+"
# "HAMLET." / "FIRST MURDERER." / "MRS. MAR." / "1 AVOC:" / "Mrs. MALAPROP" / "ANNA--" / "VIVIE [decisively]"
CAPS_LABEL = re.compile(rf"^_?((?:{COURTESY})?(?:\d\s+)?[A-Z][A-Z’'\-]+\.?(?:\s+(?:[A-Z][A-Z’'\-]+\.?|of|de|the|la|le)){{0,3}})_?"
                        r"(?=\s*$|\s*[.:]|\s*--|\s*—|\s+[\[(]|\s{2,})")
# "Lodo.   Your sister…" / "_Arch_. Why…"
# Also "_Cha._ Ha!" (full stop inside the italics) and "Sir _Geo._ There…" (title before the label).
TITLE_LABEL = re.compile(r"^(?:(?:Sir|Lady|Mrs?\.) )?_?([A-Z][a-z]+(?:\.\s?[A-Z][a-z]+)?)(?:_?\.|\._)(?=\s{2,}|\s+\S|\s*$)")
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
    m = (CAPS_LABEL if style == "caps" else TITLE_LABEL).match(s)
    if not m:
        return None, line
    label = m.group(1).strip().rstrip(".")
    if style == "caps" and (label.split()[0].rstrip(".") in NOT_SPEAKERS or label.rstrip(".") in NOT_SPEAKERS):
        return None, line
    rest = s[m.end():].lstrip()
    rest = re.sub(r"^(?:_?\.|:|--|—)\s*", "", rest)
    return label, rest


def speaker_labels(lines):
    """Labels that recur often enough to be speakers, and the label style the play uses."""
    best = (0, "caps", set())
    for style, minimum in (("caps", 3), ("title", 5)):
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


def play_names(body, labels, title, author_name, front=""):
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
    if len(names) > 150 and sum(italic.values()) >= 50:
        names = {w for w in italic if w not in ALWAYS_OK_CAPS and w not in ROLES}
    every_cap = collections.Counter(re.findall(r"\b[A-Z][a-zà-ÿ]+\b", text))
    lower_all = collections.Counter(re.findall(r"\b[a-zà-ÿ]+\b", text))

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


def excerpt_id(title, text):
    """Stable ID for an excerpt: the same work and text always give the same ID."""
    return "x" + hashlib.sha1(f"{title}\n{text}".encode("utf-8")).hexdigest()[:10]


def load_dropped():
    """IDs of excerpts a reviewer marked "drop" (build/review.csv, if present)."""
    path = here / "review.csv"
    if not path.exists():
        return set()
    return {r["excerpt_id"] for r in csv.DictReader(open(path, encoding="utf-8")) if r["decision"] == "drop"}


def choose(paras, cands):
    """Best candidate per slice. In prose works every third slice prefers dialogue
    (up to MAX_DIALOGUE); in plays every passage is speech, so each slice simply
    takes its best verse or prose passage."""
    slices = collections.defaultdict(lambda: collections.defaultdict(list))
    for idx, kind, t in cands:
        slices[idx * EXCERPTS_PER_WORK // len(paras)][kind].append(t)
    chosen, dialogue = [], 0
    for s in sorted(slices):
        pools = slices[s]
        if pools["verse"] or pools["speech"]:
            best = max(((k, t) for k in ("verse", "speech") for t in pools[k]), key=lambda kt: style_score(kt[1]))
            chosen.append(best)
        elif s % 3 == 1 and dialogue < MAX_DIALOGUE and pools["dialogue"]:
            chosen.append(("dialogue", max(pools["dialogue"], key=style_score)))
            dialogue += 1
        elif pools["narration"]:
            chosen.append(("narration", max(pools["narration"], key=style_score)))
    return chosen[:EXCERPTS_PER_WORK]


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

    errors = []
    dropped = load_dropped()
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
            text = exclude_sections(text, w.get("exclude") or "")
        except ValueError as err:
            errors.append(f"{w['title']}: {err}")
            continue
        if w.get("form") == "play":
            text = cut_play_end(text)
            paras, labels = speech_pieces(text)
            full = strip_gutenberg((here / "cache" / f"pg{w['pg_ids'].split()[0]}.txt").read_text(encoding="utf-8-sig"))
            front = full[:full.find(w["start_marker"])] if w.get("start_marker") else ""
            names = Names(play_names(text, labels, w["title"], a["display_name"], front))
            found = play_candidates(paras, names)
        else:
            paras = list(paragraphs(text))
            names = Names(banned_words(paras, w["title"], a["display_name"]))
            found = candidates(paras, names)
            if w.get("form") == "essay":
                # Essays quote other writers; a passage with any quotation marks is never used.
                found = [(idx, kind, t) for idx, kind, t in found if kind == "narration" and not QUOTE_MARKS.search(t)]
        cands = [(idx, kind, t) for idx, kind, t in found if excerpt_id(w["title"], t) not in dropped]
        if not paras:
            errors.append(f"{w['title']}: no text found")
            continue
        chosen = choose(paras, cands)
        work_id = f"w{n + 1}"
        out_works.append({"id": work_id, "author_id": a["author_id"], "title": w["title"],
                          "published": w["pub_display"], "note": w["pub_note"], "form": w.get("form") or "novel",
                          "gutenberg_ids": w["pg_ids"].split()})
        for kind, t in chosen:
            out_excerpts.append({"id": excerpt_id(w["title"], t), "work_id": work_id, "kind": kind, "text": t})
        report.append((w["title"], len(paras), len(cands), len(chosen),
                       sum(1 for kind, _ in chosen if kind in ("dialogue", "verse"))))

    data = {"authors": out_authors, "works": out_works, "excerpts": out_excerpts}
    # Written as a script so the site also works when opened straight from disk (file://).
    dest = root / "docs" / "data" / "quiz.js"
    dest.write_text("window.QUIZ_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    for title, p, c, k, d in report:
        flag = "  <-- few excerpts" if k < EXCERPTS_PER_WORK else ""
        print(f"{title[:40]:40} pieces {p:5}  candidates {c:6}  kept {k:2} (dialogue/verse {d}){flag}")
    for e in errors:
        print("ERROR", e)
    if errors:
        raise SystemExit(f"{len(errors)} works failed; quiz.json written without them")
    n_dialogue = sum(1 for e in out_excerpts if e["kind"] == "dialogue")
    if dropped:
        print(f"{len(dropped)} excerpts excluded by review decisions (build/review.csv)")
    print(f"\n{len(out_authors)} authors, {len(out_works)} works, {len(out_excerpts)} excerpts "
          f"({n_dialogue} with dialogue) -> {dest}")


if __name__ == "__main__":
    main()
