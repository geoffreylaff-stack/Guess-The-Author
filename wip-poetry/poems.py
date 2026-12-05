"""poems.py TITLE-SUBSTRING|=EXACT-TITLE [-v]  : show the poem split for a works.csv poetry row."""
import sys, csv, re
sys.path.insert(0, '/home/user/guess-the-author/build')
import build_excerpts as B
here = B.here
works = list(csv.DictReader(open(here / 'works.csv', encoding='utf-8')))
authors = {r['author_key']: r for r in csv.DictReader(open(here / 'authors.csv', encoding='utf-8'))}
key = sys.argv[1]
author_key = None
if ':' in key and not key.startswith('='):
    author_key, key = key.split(':', 1)  # "Dickinson:=Poems"
for w in works:
    if author_key and w['author_key'] != author_key:
        continue
    if w['form'] != 'poetry' or not (w['title'] == key[1:] if key.startswith('=') else key.lower() in w['title'].lower()):
        continue
    text = ''
    starts = (w.get('start_marker') or '').split(' || ')
    for k, pg in enumerate(w['pg_ids'].split()):
        raw = (here / 'cache' / f'pg{pg}.txt').read_text(encoding='utf-8-sig')
        text += B.cut_body(B.strip_gutenberg(raw), starts[k] if k < len(starts) else '', w.get('end_marker')) + '\n\n'
    text = B.exclude_sections(text, w.get('exclude') or '')
    poems = B.split_poems(text, w.get('poems') or '')
    names = B.Names(B.poetry_names(text, w['title'], authors[w['author_key']]['display_name']))
    cands = list(B.poem_candidates(poems, names))
    per = {}
    for idx, kind, t, poem in cands:
        per[poem] = per.get(poem, 0) + 1
    print(f"== {w['title']}: {len(poems)} poems, {sum(len(s) for _, s in poems)} stanzas, {len(cands)} candidates; names {len(names)}")
    verbose = '-v' in sys.argv
    for name, sts in poems:
        verse = [s for s in sts if s]
        print(f"  {str(name)[:60]:60} st {len(verse):3} prose {len(sts)-len(verse):2} cand {per.get(name,0)}")
        if verbose:
            for s in sts[:2]:
                print('      |', ' / '.join(s[:3]) if s else '<prose>')
    if '-n' in sys.argv:
        print(sorted(names))
