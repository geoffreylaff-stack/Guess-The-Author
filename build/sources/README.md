# Texts not on Project Gutenberg

A work whose text is not on Project Gutenberg can be kept here as a UTF-8
plain-text file with one paragraph per line (blank lines are ignored). Word-joiner
characters (U+2060) are removed when the build reads it. Its row in `build/works.csv` names it in the `pg_ids` column as
`file:NAME` (for example `file:larsen-quicksand.txt`). The file holds only the
work itself, with no site header, navigation or licence, so `start_marker` and
`end_marker` work on it exactly as they do on a Gutenberg text.

The file is committed to the repository, so only public-domain texts go here.
`fetch_texts.py` checks that each file exists. `verify_wikidata.py` has no
Gutenberg ID to look the work up with, so its dates are checked on the web by
hand and recorded in `date_status`. On the answer card the quiz shows no
"Read the full text" link for such a work, because the link only ever points
to Project Gutenberg.
