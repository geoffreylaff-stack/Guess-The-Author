# Poetry: working notes

Poetry is built (84 works, 53 poets). The rules are in README.md, "Poetry rules".

## User decisions for poetry
1A each long poem or original collection is a work, dated by first publication ·
2C whole stanza (or two short ones) for stanzaic poems, sentence-bounded runs of
whole lines otherwise · 3B 4–12 lines, ≤ ~500 chars · 4A keep line breaks, drop
indentation · 5A famous lines allowed · 6A same name rule as fiction, ignoring
line-initial capitals · 7 Dickinson: 1890s Todd/Higginson text with a note;
Whitman: dated 1855, quoted from the final edition, with a note ·
reveal shows the poem title: "Ode to a Nightingale," in Lamia, Isabella… (1820).

## How the rows are kept
- wip-poetry/rows.py: NEW rows (author_key, title, pg_ids, pub_display, P, poems mode,
  start, end, pub_note[, exclude]); STATUS = date evidence per work; ADATES = life-date
  evidence per new poet.
- `python3 wip-poetry/apply.py` (from the repo root) rewrites build/works.csv and
  build/authors.csv as the non-poetry rows plus these.
- `python3 wip-poetry/poems.py "Author:TitleSubstr" [-v]` shows how a work splits into poems.

## Open points
- Pound and D. G. Rossetti were not added; Gutenberg has Personae, Lustra, Hugh Selwyn
  Mauberley and The House of Life. No reason was recorded for leaving them out.
- Thin works: The Pied Piper 11 excerpts, The Scholar-Gypsy 11, Marianne Moore's Poems 14,
  Alastor 15.
- Hopkins #22403 has some transcription typos.
- One-off place names (e.g. "Park Avenue") and names at the start of a verse line can pass the
  automatic name filter: add them to build/banned_names.csv (no manual review sheet).
