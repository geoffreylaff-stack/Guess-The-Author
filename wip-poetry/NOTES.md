# Poetry work in progress (paused)

Paused at the user's request so the non-poetry (essay) additions can be made
first. Resume from here once those are merged.

## User decisions for poetry (from the conversation)
1A each long poem or original collection is a work, dated by first publication ·
2C whole stanza (or two short ones) for stanzaic poems, sentence-bounded runs of
whole lines otherwise · 3B 4–12 lines, ≤ ~500 chars · 4A keep line breaks, drop
indentation · 5A famous lines allowed · 6A same name rule as fiction, ignoring
line-initial capitals · 7 Dickinson: 1890s Todd/Higginson text with a note;
Whitman: Gutenberg text dated 1855 with a "quoted from the text of…" note ·
reveal shows the poem title: "Ode to a Nightingale, in Lamia, Isabella… (1820)".

## State of the code (build/build_excerpts.py on this branch)
- form "poetry": split_poems(body, mode) -> [(poem title, stanzas)], poem_candidates,
  poetry_names; excerpts get a "poem" field. works.csv has a new "poems" column:
  "" / "sub" / "single" / "firstline" / "sonnet" / "re:REGEX", plus flags "+col0", "+wrap".
- cut_body: start markers beginning "^^" = last regex match anywhere.
- Handles: epigraphs and their sources, editors' notes/glosses, letter-spaced titles,
  numbered parts vs numbered untitled poems, PART/BOOK/CANTO headings, "ANOTHER."
  titles, FOOTNOTES headings, number lines with no blank line before the poem.
- Not done: site changes (poem title on reveal, tagline), README, review sheet,
  regression check against wip-poetry/../quiz_main226 (save origin/main quiz.js first),
  date verification (Wikidata + web), checking sample excerpts by eye.

## Works list (wip-poetry/rows.py; apply.py rewrites works.csv/authors.csv = main's rows + NEW)
Rows with markers done and split checked with poems.py: Shepheardes Calender, Faerie
Queene (#15272, not #6930 whose editorial text is copyright-reserved), Astrophel and
Stella, Shakespeare Sonnets, Hero and Leander, Donne Songs and Sonnets (untested),
Hesperides, Paradise Lost (#20, 1667 ten-book text), Paradise Regained, Pope x3,
Wheatley, Cowper, Blake, Wordsworth (untested), Coleridge x2, Byron x2, Shelley
(Alastor, Adonais #10119), Keats x3, EBB x2, Tennyson x3, R. Browning (Pied Piper,
Christmas-Eve: his Gutenberg "Men and Women"/"Dramatic Romances" follow the later
regrouping, not the original volumes), Longfellow x2, Whittier, Whitman (Leaves only;
Drum-Taps #8801 is the later cluster, dropped).

Next to do (texts already cached in build/cache except where noted):
- Hopkins #22403: start r"^_EARLY POEMS_", end r"^UNFINISHED POEMS", mode
  r"re:_?\d+\n([^\n]+)(?:\n[^\n]+)?_?" (italic numbered titles); posthumous 1918, ed. Bridges.
- Dickinson #2678, #2679: mode "firstline", start r"^\s+LIFE\.\s*$".
- Arnold: The Scholar-Gypsy from #54985 (start "^^_THE SCHOLAR-GYPSY\._", end r"^_THYRSIS\._", 1853).
- C. Rossetti #16950: Goblin Market… (1862) start r"^GOBLIN MARKET, AND OTHER POEMS, 1862\s*$",
  end r"^THE PRINCE'S PROGRESS, AND OTHER POEMS, 1866"; Prince's Progress (1866) start
  "^^THE PRINCE'S PROGRESS, AND OTHER POEMS, 1866", end r"^MISCELLANEOUS POEMS, 1848-69".
- Swinburne: Poems and Ballads First Series #35402 (1866), Songs Before Sunrise #4072 (1871).
- Then: Hardy #3167 #3168, Kipling #2819, Housman #5720 #7848, Wilde #301, S. Crane #40786,
  Poe #1065, Yeats #32233 #32491 #36865, Robinson #313 #1035, Masters #1280, Frost #3021 #3026
  #29345, Brooke #33902, Owen #1034, Sassoon #8930, E. Thomas #22423, T. S. Eliot #1459 #1321,
  H.D. #28665 #28666, A. Lowell #1020 #841, Teasdale #596 #442 #591, Millay #109 #4399 #1247,
  Stevens #78743, W. C. Williams #51997 #35667, Moore #62833, McKay #64989, J. W. Johnson
  #17884, Hughes #74745, Cullen #70543 #77442.
- Excluded and to report: Burns (Scots), Chaucer (Middle English), translations,
  Lyrical Ballads (joint), Pound, Sandburg (Chicago Poems not on Gutenberg), Herbert
  (The Temple not found), Marvell, D. G. Rossetti, Dunbar (only Complete Poems).
