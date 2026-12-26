# Guess the Author

A static quiz website. Each question shows a short passage quoted word for word from a classic
English-language novel, story, play, poem or essay, and the player picks its author. After each
answer the site shows the author's name and dates, plus the title and date of the work (and, for poetry,
the title of the poem).

Before a round the player chooses three settings, which the browser remembers:

- **Questions Per Round:** 5, 10 or 15 (default 10). A saved choice of 20 or 25 from before reverts to 10.
- **Choices Per Question:** 3, 4 or 5 (default 3).
- **Degree of Difficulty:** Easy, Medium or Hard (default Easy), which sets how close the wrong
  answers are to the right one (below).

The settings menus are on the start screen only. The page at the end of a round shows the score,
each question's answer, and the settings the round was played with (for example "This round: 10
questions, 3 choices, Medium"). **Play another round** starts a new round with the same settings;
**Start Over** returns to the start screen, where they can be changed.

The wrong answers are drawn from authors who meet the level's limits:

| Level | Same form as the excerpt | Work written within | Born within | Pool of wrong answers |
|---|---|---|---|---|
| Easy | not required | 75 years | 100 years | 60 authors |
| Medium | required | 25 years | 40 years | 10 authors |
| Hard | required | 12 years | 30 years | 6 authors, topped up within Medium's limits |

- "Same form" means a work in the excerpt's form (novel, poetry, play or essay). Each candidate is
  dated by their work, in that form (or any form, on Easy), written nearest to the excerpt's work.
  "Born within" is measured from the right author's birth year.
- A work's date here is the year it was written: its publication year, except for 27 works
  published 10 or more years after they were written, such as Pepys's diary (kept 1660–69,
  published 1825). These have a `written` year in `build/works.csv`; see "Written dates" below.
- In date order, the quiz takes a run of candidates one longer than the pool, which includes the
  right author at a random place, and draws the wrong answers at random from the others in the run.
  A small pool keeps the wrong answers close in time. Because the right author's place is random,
  it is not usually the middle one of the answers by date. Candidates with the same date are put
  in random order.
- On Hard, when fewer than 6 authors meet the limits, the nearest other authors in the same form
  are added until there are 6: nearest by date of work, then by birth, ties in random order. Only
  authors within Medium's limits (a work written within 25 years, born within 40) are added. For
  *Pride and Prejudice* (1813) the limits give Edgeworth 1812, Scott 1814, Mary Shelley 1818 and
  Irving 1820, and Cooper 1826 and Radcliffe 1794 are added. In periods with few authors in a form
  the pool can stay under 6 (for 15% of excerpts); if it is too small for the number of answers,
  the next easier level is used, as below. Bacon's *Essays* (1612), for example, have no other
  essayist within 25 years, so their wrong answers come from Easy's limits (any form).
- When a level has too few candidates for the number of answers, the next easier level's limits
  are used (Hard, then Medium, then Easy); if even Easy has too few, the authors of any form born
  nearest the right one are used.
- In simulations of 30,000 questions per setting, the wrong answers' works were written a median
  of 8 years from the excerpt's on Easy, 3 on Medium and 2 on Hard; about 42% of Easy's wrong
  answers wrote in the excerpt's form, against about 96% on Medium and Hard. With 3, 4 and 5
  answers, Hard used an easier level for 3.3%, 4.3% and 5.9% of questions, and its wrong answers'
  works were written a mean of 5.5–6.1 years from the excerpt's (90th percentile 15–16, largest
  76–81). Before the top-up was capped (when it added the nearest authors in the same form however
  far off), those figures were 0%, a mean of 7.2–7.4 years and a 90th percentile of 18–19 (largest
  153); before Hard had a minimum pool at all, Hard used an easier level for 7–19% of questions.

Every work was written and first published in English. Translations are excluded.

The site is plain HTML, CSS and JavaScript (`docs/`). It has no server and makes no network
requests, so it can be hosted anywhere static, such as GitHub Pages, or opened straight from disk.

## Publishing

GitHub Pages serves the site from the `docs/` folder on `main`. In the repository's
**Settings → Pages**, choose **Deploy from a branch**, branch `main`, folder `/docs`.
`docs/.nojekyll` tells Pages to serve the files exactly as they are, without running Jekyll.

### Updates and browser caching

GitHub Pages lets browsers reuse a saved copy of each file for 10 minutes
(`Cache-Control: max-age=600`), and site owners cannot change this. After that, the browser asks
whether the file has changed, so a visitor who comes back later gets the new version. Two things
make updates reliable:

- **Fingerprinted links.** `build/stamp_version.py` adds a fingerprint of each file's contents to
  its link in `index.html` (`app.js?v=fff978444f`). A page therefore always loads the files that
  were published with it, never a mix of old and new.
- **An update check for open tabs.** A tab left open keeps running the version it loaded. The
  script also writes the site version into `index.html` and `docs/version.json`. When a round
  starts, `app.js` fetches `version.json`, bypassing the cache. If the live version differs, it
  loads the new page and starts the round there. If the server still sends the old page (its
  caches can lag behind), the tab tries again at a later round start: at most 5 loads per new
  version, at least 1, 2, 4 and then 8 minutes apart, each from a new address so no saved copy
  is reused. It never reloads mid-round, and it carries on without reloading if the check fails,
  takes over 3 seconds, browser storage is blocked, or the site was opened from disk.

`build_excerpts.py` runs the stamp automatically. **After editing any other file in `docs/`, run
`python3 build/stamp_version.py`** before committing. `python3 build/stamp_version.py --check`
reports whether `docs/` is stamped up to date.

## How the quiz data is made

The quiz data (`docs/data/quiz.js`) is generated once, offline, by the scripts in `build/`:

1. **`fetch_texts.py`** downloads the plain-text editions listed in `works.csv` from the
   Project Gutenberg mirror at `gutenberg.pglaf.org`, waiting 2 seconds between requests. It also
   downloads Gutenberg's catalog CSV. It refuses to download any work whose catalog entry is not in
   English or credits a translator. (This check relies on Gutenberg's credits; a translation with
   no credited translator would not be caught, so check new works by hand too.) Gutenberg's
   [robot-access policy](https://www.gutenberg.org/policy/robot_access.html) forbids automated
   access to www.gutenberg.org itself but permits mirrors and catalog downloads. Some books are
   missing from the mirror's `cache/` tree; for those the script falls back to the mirror's main
   tree (`1/4/7/1473/1473-0.txt`, then `-8.txt`, then `.txt`). Downloads are cached in
   `build/cache/` (not committed) and never fetched twice.
2. **`verify_wikidata.py`** cross-checks each work's publication year, and each author's birth and
   death years, against Wikidata. It matches books by their Gutenberg ebook number (Wikidata
   property P2034) and writes `wikidata_check.csv` for review.
3. **`build_excerpts.py`** strips the Gutenberg header and footer and cuts each text to the
   author's own words, starting at its opening words and skipping introductions by other people,
   contents pages and bundled extra material. It then picks up to 25 excerpts per work, spread
   evenly through the book or play, tops up any author left with fewer than 50 (see "Excerpt
   rules" below), and writes `docs/data/quiz.js`. It then runs
   `stamp_version.py` (see "Updates and browser caching" above).

```bash
cd build
python3 fetch_texts.py
python3 verify_wikidata.py
python3 build_excerpts.py
```

### Excerpt rules

Excerpts are 1–4 whole sentences (150–380 characters) from a single paragraph. A passage is
rejected if it:

- contains a character or place name. This covers any capitalised word that recurs in the book as a
  name, any word that starts with such a name ("Lilliputians" as well as "Lilliput"), and any
  courtesy title followed by a name ("Mr. Darcy"). Pronouns are fine.
- contains a word from the book's title or the author's name;
- quotes speech that starts or ends outside the excerpt. Dialogue is allowed only when every
  quotation opens and closes inside the passage. Straight quotation marks (`"`) must also face the
  right way: one after a space or dash and before a word opens a quotation, any other closes one,
  so `...at Poona," he continued, "I managed...` (which starts partway through a speech) is
  rejected. In verse, a `"` at the start of a line may continue an open quotation, the old
  convention for speeches over several lines. Single quotes, straight (`'`) or curly (`‘’`), are
  checked too, telling quotation marks from elisions ('tis, 'em, goin', o') and possessives
  (boys') by where they stand: a quote after punctuation (`spell.’`, `,' he said`) closes a
  quotation, so a passage starting partway through a speech is rejected; one at the start or
  after punctuation and a space opens one, unless it begins a known elision; one after a letter
  (`goin'`, `farther' was`) closes an open quotation only provisionally. Every quotation opened
  must close inside the passage.
- comes from verse or a chapter epigraph (often written by someone else);
- is mostly non-English, or contains headings, footnotes or illustration markers. A footnote's own text
  (a paragraph starting "{4}" or "[4]", and any indented paragraphs that continue it) is never quoted.
  Reference marks inside a passage ("[16]", page numbers such as "{203}", lettered notes such as
  "{51a}") are removed;
- contains a racial or ethnic slur. This is an editorial choice; the passages are period text.

Each book is divided into 25 equal slices, and the best passage is taken from each slice. Every
third slice prefers a passage with dialogue, so at most 8 of a work's 25 excerpts contain dialogue
and they are spread through the book. The rest are narration, chosen for varied vocabulary so they
reflect the author's style rather than plot details. Text is verbatim from the Gutenberg edition,
except that whitespace is normalised and the underscores Gutenberg uses for italics are removed.

Three works are not from Gutenberg: Nella Larsen's novels *Quicksand* (1928) and *Passing* (1929),
and her short story "Sanctuary" (*The Forum*, January 1930), none of which is in the Gutenberg
catalog. The project owner supplied all three texts as files in `build/sources/` (for *Quicksand*
they had asked for the copy in Lehigh University's African American Fiction digital anthology,
which blocks automated downloads). The files are kept exactly as supplied; the build reads each as
one paragraph per line, removes invisible word-joiner characters (U+2060) and turns non-breaking
hyphens (U+2011) into plain ones. On the answer card a work with no Gutenberg ebook number shows no
"Read the full text" link.

The files follow Standard Ebooks' typesetting, whose tools modernise some spellings and hyphenated
compounds. Two of them were compared word for word with OCR texts of Internet Archive scans of the
first printings, kept beside them: *Passing* with the 1929 Knopf printing
(`larsen-passing-1929-ocr.txt`, item `passing00lars`) and "Sanctuary" with the January 1930 *Forum*
(`larsen-sanctuary-1930-ocr.txt`, from item `sim_forum-and-century_1930-01_83_1`). For *Passing*
99.5% of the file's words match; the differences are partly OCR misreadings and partly real changes
in the file, such as "goodbye" for the printing's "good-bye", "forever" for "for ever", "weekend"
for "week-end" and "Redfelds" for "Redfields". For "Sanctuary" 99.2% match, and the differences
seen are OCR misreadings (words run together, the large opening capital, page headings).
`build/sources/check_against_print.py` marks every difference, of either kind, as unverified and
adds any excerpt that touches one to the drop list, so every excerpt from these two works matches
its first printing word for word. Punctuation is not compared, since the OCR's is unreliable.
*Quicksand* has not been checked against a 1928 copy, so its passages may differ from the printing
in spellings like these. (The 1929 printing of *Passing* itself uses "today", "tonight" and
"someone", so those spellings are not signs of modernisation.)

"Sanctuary" was Larsen's last publication. Soon after it appeared, readers pointed out its close
resemblance to "Mrs. Adis", a story by the English novelist Sheila Kaye-Smith; *The Forum*'s
editors accepted Larsen's account that the resemblance was coincidental, and scholars still debate
it. The story is included as Larsen's, as published. Its dialect spelling "niggah" was added to the
slur filter.

Zitkála-Šá's *Old Indian Legends* (1901) retells Dakota legends in her own English prose. Her
*American Indian Stories* (1921) is quoted without its closing essay, "America's Indian Problem",
which quotes a 1915 government report at length; several of the book's pieces first appeared in
*The Atlantic Monthly* (1900, 1902) and *Harper's* (1901), as the answer card notes.

Isaac Asimov's five stories are the latest works in the quiz (1940–1958). Most of his work is still
under copyright; these magazine stories are in the US public domain because their copyrights were
not renewed, as Gutenberg's transcriber's notes record. Three of the Gutenberg texts open with the
magazine editor's blurb, which the start markers skip.

Aldous Huxley is quoted from eleven books of 1916–1925: four of poems, three novels, three
collections of stories and the essays of *On the Margin*. His later books, *Brave New World* (1932)
among them, are still under US copyright. Two short plays inside the story collections
("Happy Families" in *Limbo*, "Permutations among the Nightingales" in *Mortal Coils*) are left
out, since the prose rules would quote their speaker labels and stage directions. The poetry books
leave out four poems in French (*Jonah*), two translations from the French (*The Defeat of
Youth*) and three poems that first appeared in *Jonah* and were printed again in the later books.

Thirty authors were added together in December 2026, from a list of 44 that the quiz's owner
asked for. Eighteen are quoted from fiction, memoirs and nature writing, and twelve from other
non-fiction. Notes on their texts:

- Pepys's diary is quoted from Lord Braybrooke's selection (first published 1825), and Boswell's
  *Life of Johnson* from Charles Grosvenor Osgood's abridgement (1917). Both use the authors'
  own words, but less of them than the full texts.
- Gibbon's *Decline and Fall* is quoted from the Milman edition, whose Gutenberg text has no
  notes; his *Memoirs* stop before Lord Sheffield's postscript and the letters he added.
- Addison's *Essays and Tales* (Morley's selection, 1888) holds only Addison's *Spectator* papers;
  their Latin mottoes and the verse translations below them are never quoted.
- Strachey's bibliographies, Ruskin's footnotes and the transcribers' notes of several books are
  cut with markers or `exclude`.
- Ruskin's *The King of the Golden River*, a fairy tale, uses the novel rules; his other books and
  all the other non-fiction use the essay rules, so their many quotations from other writers are
  never excerpted.
- Holmes's *The Autocrat of the Breakfast-Table* is quoted as essays, though some of it is talk
  at the table: the essay rules leave out every passage in quotation marks.

Of the other fourteen names, three have no text on Gutenberg (John Ford, George Herbert, Andrew
Marvell). Burns is left out because he wrote mostly in Scots. Of the remaining ten, nine were
added later the same month; the tenth, William Cullen Bryant, is not included.

- Six poets: John Clare (*Poems Chiefly from Manuscript*), Thomas Gray, Edward Lear (*Nonsense
  Songs* and *Laughable Lyrics*), Vachel Lindsay (*General William Booth Enters into Heaven* and
  *The Chinese Nightingale*), Isaac Rosenberg (*Poems*, 1922) and D. G. Rossetti (*The Blessed
  Damozel* and *The House of Life*). Two more works by authors already in the quiz were added with
  them: William Morris's *The Defence of Guenevere* and James Russell Lowell's *A Fable for
  Critics*.
- Gray is quoted from W. J. Rolfe's *Select Poems* (1876) as two works, each as first published:
  the *Elegy* (1751) and the two Pindaric *Odes* (1757). Rolfe's collection as a whole is a later
  regrouping, which the poetry rules do not quote as one work.
- *The House of Life* is dated 1881, when the complete sequence appeared in *Ballads and Sonnets*;
  the note gives its earlier, partial printings.
- Lindsay's "The Booker Washington Trilogy" and the sermon after it in *The Chinese Nightingale* are
  left out for their racial caricature.
- Bryant is left out because Gutenberg's texts of his poems are later collected editions (such as
  the 1854 *Poems*), not his original collections, the same reason Dunbar is left out. *The Little
  People of the Snow* (1873) is a separate book, but the poem had already appeared in his *Poems*
  of 1871.
- Four playwrights: Middleton (*A Trick to Catch the Old One*, *A Mad World, My Masters*, *A
  Chaste Maid in Cheapside* and *Women Beware Women*, from Alexander Dyce's edition, 1840),
  Steele (*The Funeral*, *The Lying Lover*, *The Tender Husband* and *The Conscious Lovers*, from
  G. A. Aitken's Mermaid edition, 1894), Wycherley (*The Country Wife* and *The Plain Dealer*,
  from W. C. Ward's edition, 1893) and Addison, whose *Cato* (1713) joins his essays. Middleton's
  collaborations (*The Changeling* with Rowley, *The Roaring Girl* with Dekker) are left out.
- *Cato* is quoted from Gutenberg's only text, Mrs. Inchbald's acting edition ("as performed at
  the Theatre Royal, Covent Garden", from the prompt book), as the answer card notes. An acting
  text can cut lines; it has not been compared with the 1713 printing. Farquhar's *The Recruiting
  Officer*, added earlier, is also an Inchbald acting text.

Mary Mapes Dodge (1831–1905; Gutenberg's catalog gives 1830) is quoted from *Hans Brinker; or, The
Silver Skates* (1865), *Donald and Dorothy* (1883) and her verse for children, *Rhymes and Jingles*
(copyright 1874; the title page is dated 1875). The *Hans Brinker* text is a later edition that adds
her 1873 "Letter from Holland", which the start marker skips. In *Rhymes and Jingles* many poems
have no title and are set apart by rows of hyphens, which the `rules` flag reads as poem breaks; the
section heading "Garden Songs" is not shown as a poem's title. *Po-No-Kah* (on Gutenberg in a 1903
edition) is left out, because its first publication could not be confirmed.

Every author gets at least 50 excerpts where the texts allow (`AUTHOR_MIN` in
`build_excerpts.py`). An author whose works give fewer, such as a poet with one collection, gets
more from passages the slices did not choose, one at a time to whichever of its works has the
fewest so far. Within a work the extra passages are again spread over equal slices, never overlap
a chosen passage or each other, never repeat one (a refrain, a returning stanza), and keep dialogue
to a third of the work's excerpts. The 25 chosen per work are unchanged by this. The build lists
any author still under 50; at present Marianne Moore (20), whose one collection on Gutenberg,
*Poems* (1921), has no more usable passages, Edward Lear (15) and Thomas Gray (49).

Name filtering is automatic, so a name used only once or twice in a book can still slip through.
New excerpts are checked automatically for leftover names (rare capitalised words), repeated
passages and quotation marks; names found this way go in `build/banned_names.csv`.

### Play rules

Plays (`form` = `play` in `works.csv`) are quoted from spoken lines only:

- Speaker labels are found automatically. A label is a capitalised name at the start of a line
  ("HAMLET.", "MRS. MAR.", "VOLP:", "ANNA--", "Mrs. MALAPROP", "VIVIE [decisively]") or, in some
  editions, an abbreviation ("Lodo.", "_Arch_.") or an italic name with a colon ("_Magistrate_:",
  "_Darby:_", in Lady Gregory's plays) that recurs through the play. A label may include an
  initial followed by a full stop ("SIR B.", "C. GIRL." in Dyce's Middleton). A minor
  character's label used fewer than three times is not recognised, so the automatic checks look
  for leftover labels.
- Speaker labels, stage directions, act and scene headings, cast lists, prologues before the first
  scene's opening words, and epilogues, notes or appendices after the play are never quoted.
- A stage direction splits a speech into separate pieces, and an excerpt never joins two pieces,
  so every excerpt is one continuous run of the printed text. Bracketed directions always split.
  Parenthesised ones split too when they look like directions ("(To him.)", "(aside)") or when the
  play uses parentheses for directions throughout.
- Verse is 3–10 whole lines that start and end a sentence, shown with its line breaks. A speech
  counts as verse when at least 90% of its lines start with a capital and no line is longer than
  66 characters. Italic verse (songs and letters) is skipped. Prose speeches follow the same
  sentence rules as novels.
- Lines for several speakers at once ("ALL.", "BOTH.") are not speaker labels, so a passage that
  contains one is skipped rather than quoted with the label inside it.
- Early 18th-century printings capitalise most nouns but italicise names ("a Man that wants Money",
  "_Charles_"). When a play prints names this way, the italicised words are the banned names
  (as also in prose printed this way, such as Behn's *Oroonoko*, where over 12% of the words after a
  lower-case word are capitalised),
  except words that are italic less than half the times they are capitalised, or are common words
  such as "And": stage directions and songs are italic too.
- Banned names also include the words of speaker labels (unless they are roles such as "King" or
  are mostly used in lower case), the full names behind abbreviated labels ("CORB" → Corbaccio),
  and the names in the cast list.

Plays are dated like novels, by first publication as a book, including a collection such as Shaw's
*Plays Pleasant*. Earlier printing in a periodical goes in the note, as serialization does for
novels. The note also gives the first performance, or when the play was written if no first
performance is recorded: `1603` with the note `First Quarto; written c. 1599–1601`.

Spelling follows the standard reading editions. For Shakespeare that means modern spelling, as in
the Folger, Arden and Oxford editions: spelling and punctuation are modernised but no word is
changed. Gutenberg's modern-spelling Shakespeare files do not say which printed edition they
follow. Some Gutenberg editions were rejected as non-standard: *The School for Scandal* (#1929)
follows Sheridan's manuscripts, and *Pygmalion* (#3825) adds apostrophes that Shaw's printed text
leaves out.

### Essay rules

Essays (`form` = `essay` in `works.csv`) follow the novel rules, with these differences:

- The form was first used only for collections of essays. It now covers other non-fiction prose
  as well: histories (Gibbon, Carlyle), biographies (Boswell, Strachey), treatises and pamphlets
  (Burke, Paine, William James), memoirs and autobiographies (Douglass, Washington, Hudson,
  Gibbon), nature writing (Muir) and one diary (Pepys). They were added at the request of the
  quiz's owner, and the same rules apply to them. Letters are still not included.
  Where a book mixes in something else, that part is left out with `exclude`
  (for example the one story in *The Souls of Black Folk*, and the two dialogues in Wilde's
  *Intentions*, whose speaker names would appear in the excerpts).
- A passage that contains any quotation marks is never used, because essays quote other writers.
  Nor is any passage from a paragraph that opens with a quotation mark: a long quotation can run
  over several paragraphs with the marks only at their starts. (Adding this rule replaced 29
  excerpts that were in fact other writers' words quoted by Arnold, Woolf, Hume and others.)
- Two book-length essays are included as well: Wollstonecraft's *A Vindication of the Rights of
  Woman* and Fuller's *Woman in the Nineteenth Century* (which Fuller's preface calls "the
  following essay"). Each is its author's best-known work.
- Papers by other writers in periodical series (*The Rambler*, *The Idler*) are excluded, as are
  essays first published later than the dated collection (Hume's "Of the Origin of Government",
  1777; Macaulay's second Chatham essay, 1844; Pater's essay on Feuillet, added in 1890).
- Collections are dated by first publication as a book; posthumous collections say so in the note.

### Poetry rules

Poetry (`form` = `poetry` in `works.csv`) is quoted as verse, with its line breaks:

- A work is one long poem (*Paradise Lost*, *Evangeline*) or one collection as first published,
  not a later regrouping or a collected edition. It is dated by its first publication as a book.
- The text is split into poems by their headings, and each poem into stanzas or verse paragraphs
  by blank lines. An excerpt is one whole stanza of 4–12 lines, or two short stanzas together when
  one of them is under 4 lines. A longer stanza or verse paragraph gives runs of 4–12 whole lines
  that start just after a sentence ends and end with a sentence. Excerpts are at most 500
  characters.
- Line breaks are kept; indentation is dropped. Prose (prefaces, arguments, notes, prose poems) is
  never quoted.
- Famous lines are allowed.
- Names follow the novel rule. Because verse capitalises every line, only capitals in mid-line
  count, as in plays. Words of the work's title are banned too, except generic ones such as
  "Poems" or "Songs".
- Each excerpt records the title of its poem, and the answer screen shows it:
  "Ode to a Nightingale," in *Lamia, Isabella, The Eve of St. Agnes, and Other Poems*, 1820.
  A poem known only by its first line (Dickinson, Shakespeare's sonnets) is shown by that line or
  number.
- Excerpts are spread through the work by line count, up to 25 per work. Two excerpts never share
  a line: a stanza already used for one excerpt (alone or as half of a pair) is not used again.

The `poems` column of `works.csv` tells the build how the edition sets out its poems:

| Value | Meaning |
|---|---|
| (empty) | capitalised headings are poem titles |
| `single` | the work is one poem; book and canto headings are dropped |
| `firstline` | every poem is known by its first line |
| `sonnet` | numbered headings are sonnets ("Sonnet 18") |
| `sub` | as empty, but a heading straight after a title is its subtitle |
| `re:REGEX` | blocks matching REGEX are titles (group 1 if any); other headings are only breaks |

Flags can follow, each starting with `+`, for example `+col0+wrap`. They cover lines set flush left
as titles (`col0`), long lines wrapped by the edition (`wrap`, `wraplc`, `wrap2`, `joinlong`), editors'
textual notes (`apparatus`), rows of asterisks or hyphens between poems (`stars`, `rules`), subtitles and dedications
(`capsub`, `lead`), numbered parts (`numparts`), speaker headings in dialogue poems (`speakers`),
centred titles (`center`), sentences that run on across stanza breaks (`runon`), long-line
couplets (`longverse`) and a title printed above the verse with no blank line between
(`headline`). The docstring of `split_poems` in `build/build_excerpts.py` defines each one.

Some editions are later than the first printing. Where the text differs from the dated first
edition, the note says so, for example:

- Dickinson is quoted from the 1890s text edited by Mabel Loomis Todd and T. W. Higginson, who
  regularised some of her wording and punctuation.
- Whitman is dated 1855, the first edition of *Leaves of Grass*, but quoted from the final edition
  (1891–92), which he had revised and greatly enlarged.
- *The Wild Swans at Coole* is dated 1917 (Cuala Press) and quoted from the enlarged 1919 edition.

Some poems are left out of a work with `exclude`:

- translations (for example J. W. Johnson's from Spanish and German, and Huxley's from Mallarmé
  and Rimbaud);
- poems not written in English (four in Huxley's *Jonah*);
- Amy Lowell's "polyphonic prose" pieces;
- epigraphs in other languages;
- the two "Visions of Helen" in Benét's *Heavens and Earth*, whose lines carry printed margin
  glosses, and the prize committee's note and the epigraph before his "The Drug-Shop".

Some poets and works are not included:

- Chaucer (Middle English) and Burns (much of it in Scots);
- *Lyrical Ballads* (written jointly);
- Sandburg (*Chicago Poems* is not on Gutenberg), George Herbert (*The Temple* is not on Gutenberg),
  Marvell (nothing on Gutenberg) and Paul Laurence Dunbar (only the posthumous *Complete Poems*, not
  the original collections);
- Pound, not yet considered in detail: Gutenberg has *Personae*, *Lustra* and *Hugh Selwyn
  Mauberley*, so he could be added later;
- *The Waste Land*, because of its heavy quotation in other languages and Eliot's notes;
- Teasdale's *Love Songs*, which reprints many poems from *Rivers to the Sea*.

Benét's *The Bat* (1926) is not included either: it is a novelisation of a play by Mary Roberts
Rinehart and Avery Hopwood, and Gutenberg credits all three.

## Dropping excerpts

Excerpts are chosen and checked automatically; there is no manual review step. To exclude a
particular excerpt (for example, one an automated check or later research finds unsuitable), add a
row to `build/review.csv`, creating it with this header if it does not exist:

```
excerpt_id,decision,reason
x1a2b3c4d5,drop,names a character
```

`excerpt_id` is the excerpt's `id` in `docs/data/quiz.js`. Then run
`python3 build/build_excerpts.py`: a dropped excerpt is never chosen again, and its place is
taken by the next-best passage from the same part of the work. Each ID is derived from the
excerpt's work and text, so a drop stays attached to the right passage across rebuilds.

A name the automatic filter misses (one used only once or twice, or set at the start of a verse
line) can turn up again in a neighbouring passage once its excerpt is dropped. To ban it from a
whole work, add it to `build/banned_names.csv`:

```
author_key,title,names,reason
Benet,Heavens and Earth,Palomides;Tristram;Spanish Main,characters and places at line starts
```

Names are separated by semicolons. As with the automatic list, a name of five or more letters
also bans words that start with it. The build stops if a row names a work that is not in
`works.csv`.

## Adding works

1. Find the work's ebook number in the Gutenberg catalog (`build/pg_catalog.csv`, created by
   `fetch_texts.py`).
2. Add a row to `build/works.csv`. If the author is new, add a row to `build/authors.csv` too.
   - `form` is `novel` for prose fiction (novels, novellas and story collections), `play`,
     `essay` or `poetry`. Poetry also needs the `poems` column (see "Poetry rules" above).
   - `pub_display` is the year of first publication as a complete book. `pub_note` records earlier
     serial publication, for example `serialized 1854–55`. For plays, see "Play rules" above.
   - `written` (optional): the year the text was written, when that is 10 or more years before
     `pub_display` (see "Written dates" below), with its source in `written_basis`. It is used
     only to choose wrong answers of the same time.
   - `start_marker`: the work's opening words, used to skip front matter. Leave it empty to start
     at the first "Chapter I" heading. For multi-file works, give one marker per file, separated by
     ` || `.
     A marker that starts with `^` is a regular expression: the last match in the first quarter of
     the file. One that starts with `^^` is the last match anywhere (for a work deep inside a
     collected-works volume).
   - `end_marker`: optional; a regular expression marking where the author's text ends.
   - `exclude`: optional; sections to leave out, as `START >> END` regular expressions (several
     joined by ` ;; `). Each section runs from a line matching START up to the next line matching
     END, or to the end of the text if END never matches.
3. Check that the work was written and first published in English, and that the Gutenberg file
   follows a standard edition (its front matter usually names the source).
4. Run the three scripts, then read the new excerpts in `docs/data/quiz.js` before publishing.

A public-domain work that Gutenberg does not have can be added from a text file in
`build/sources/`, named in `pg_ids` as `file:NAME`; see `build/sources/README.md`. Its dates are
checked on the web, since `verify_wikidata.py` has no ebook number to look it up by.

For works still under copyright, which Gutenberg mostly does not carry, short fair-use excerpts
would need to be entered by hand. That path is not built yet.

## Written dates

The quiz picks wrong answers from authors writing at about the same time as the excerpt's work.
For most works that is the year of first publication. These 27 were published 10 or more years
after they were written, so `build/works.csv` gives them a `written` year. Where the writing
spans several years, the year is the middle of the span (a simplification). The source of each
is in the `written_basis` column.

- From dates already in the works' notes: *Macbeth* 1606, *The Tempest* 1610, *Twelfth Night*
  1601, *Doctor Faustus* 1592, *The Jew of Malta* 1589, *The Duchess of Malfi* 1613, *The
  Admirable Crichton* 1902, *What Every Woman Knows* 1908, Pepys's diary 1664 (kept 1660–69),
  *The King of the Golden River* 1841, *A Chaste Maid in Cheapside* 1612, *Women Beware Women*
  1621.
- Checked on the web: *The Way of All Flesh* 1878 (written 1873–84); Shakespeare's *Sonnets* 1595
  (mostly early to mid-1590s); *Christabel* 1798 (1797 and 1800); Housman's *Last Poems* 1907 (his
  preface: a quarter from 1922, most from 1895–1910); Dickinson's *Poems* and *Second Series*
  1862 (bulk 1858–65); Hopkins's *Poems* 1882 (mature poems 1875–89); Donne's *Songs and Sonnets*
  1603 (c. 1590–1617); *The Eternal Moment* 1908 (c. 1903–14); Bacon's *Essays* 1612 (10 essays in 1597, 38 in 1612,
  58 in 1625); Fuller's *Life Without and Life Within* 1843 (*The Dial* and
  the *Tribune*, 1840–46); Thoreau's *Excursions* 1852 (essays of 1842–62); *American Indian
  Stories* 1901 (*The Atlantic*, 1900 and 1902); Clare's *Poems Chiefly from Manuscript* 1830 (bulk
  1824–36); *In the Midst of Life* 1890 (stories of 1888–91).
- The least certain are Donne, the *Sonnets*, Thoreau, Bacon and Zitkála-Šá, whose pieces span
  many years.
- Not given a `written` year: works whose gap is under 10 years (*Astrophel and Stella*, *The
  Yellow Wallpaper*, *Fifty "Bab" Ballads*); Boswell's *Tour to the Hebrides*, whose 1773 journal
  was heavily revised for print in 1785; and Herrick's *Hesperides* and Hardy's *Wessex Poems*,
  whose composition dates were not found or not yet researched.

## Data status

`build/works.csv` (`date_status`) and `build/authors.csv` (`dates_status`) record how each date was
checked. Items marked **NEEDS CHECK** have not been verified against a source yet.
