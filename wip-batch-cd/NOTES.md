# Paused: batches C (poets) and D (playwrights) of the 44-author request

Paused at the user's request on 2026-12-06. Batches A and B (30 authors) went
ahead on branch `claude/batch-44`. This branch holds batch C's unfinished rows.
Do not merge it as it is: the rows' dates are not verified, and the build is not committed.

## Batch C: where it stopped

The rows are in build/authors.csv (7 authors), build/works.csv (12 works),
build/banned_names.csv (4 rows) and build/review.csv (3 drops). All their
dates_status/date_status say "pending".

| Work | State |
|---|---|
| Bryant, Poems (16341) | split checked (113 poems; translations excluded; `deg.` note marks dropped from titles by a `re:` title pattern) |
| Clare, Poems Chiefly from Manuscript (8672) | split checked (138 poems, italic titles); banned "Jerry" |
| Gray, Select Poems (30357) | split checked (7 poems); Greek epigraphs excluded |
| Lear, Nonsense Songs (13647) | built, but few excerpts (the build treats his capitalised creatures as names); banned Chankly, Torrible, Willeby, Cloxam, Piggy |
| Lear, Laughable Lyrics (13649) | built: only 4 excerpts; banned Tess. Consider dropping the work, or adding another Lear book |
| Lindsay, General William Booth (424) | split checked (58 poems, titles listed from the contents) |
| Lindsay, Chinese Nightingale (592) | split checked; the Booker Washington Trilogy and the sermon after it are excluded (racial caricature, as The Congo was skipped). Overlapping excerpts in "The Drunkard's Funeral" and "Alone in the Wind" dropped via review.csv; one rebuild was still needed to confirm no overlap remains |
| Morris, Defence of Guenevere (22650) | built (24 excerpts); banned Katherine, Marny |
| Rosenberg, Poems (66889) | split checked (56 poems); the play Moses, the Unicorn fragments and the section epigraphs excluded |
| D. G. Rossetti, House of Life (3692) / Blessed Damozel (52695) | built (34 / 16 excerpts) |
| J. R. Lowell, A Fable for Critics (66213) | built (18 excerpts). Lowell himself is in batch B |

Next steps for C: rebuild; rerun the excerpt checks against a pre-batch snapshot
(near-duplicates, quotation marks, capitalised words); check the remaining
capitalised words for names; then verify the dates.

## Batch D: not started

The plan from the survey:
- Addison, Cato (31592)
- Steele, plays from the Mermaid edition (55922)
- Wycherley, The Country Wife and The Plain Dealer (55426)
- Middleton, the plays he wrote alone (75603–75607)

Not addable (no Gutenberg text): John Ford, George Herbert, Andrew Marvell.
Burns is left out under the README's rule on Scots.
