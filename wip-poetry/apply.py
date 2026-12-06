"""Rewrite build/works.csv and build/authors.csv: main's rows (essays included)
followed by the poetry rows of wip-poetry/rows.py. Run from the repository root
after `git checkout origin/main -- build/works.csv build/authors.csv`."""
import csv, importlib.util, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('rows', root / 'wip-poetry' / 'rows.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
B = root / 'build'
works = [w for w in csv.DictReader(open(B / 'works.csv', encoding='utf-8')) if w.get('form') != 'poetry']
fields = list(works[0].keys())
if 'poems' not in fields:
    fields.append('poems')
for r in R.NEW:
    d = dict(zip(['author_key', 'title', 'pg_ids', 'pub_display', 'form', 'poems', 'start_marker', 'end_marker'], r[:8]))
    d['pub_note'] = r[8] if len(r) > 8 else ''
    d['exclude'] = r[9] if len(r) > 9 else ''
    d['date_status'] = R.STATUS.get((d['author_key'], d['title']), '')
    works.append(d)
with open(B / 'works.csv', 'w', encoding='utf-8', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=fields, lineterminator='\r\n', restval=''); wr.writeheader()
    for w in works: wr.writerow({k: w.get(k) or '' for k in fields})
authors = list(csv.DictReader(open(B / 'authors.csv', encoding='utf-8')))
afields = list(authors[0].keys())
have = {a['author_key'] for a in authors}
for a in R.AUTHORS:
    if a[0] not in have:
        authors.append(dict(zip(afields, a))); have.add(a[0])
    else:  # fill in date evidence for a poet added by an earlier run
        for row in authors:
            if row['author_key'] == a[0] and not row['dates_status']:
                row['dates_status'] = a[7]
with open(B / 'authors.csv', 'w', encoding='utf-8', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=afields, lineterminator='\r\n'); wr.writeheader()
    for a in authors: wr.writerow(a)
print(len(works), 'works', len(authors), 'authors')
