"""Write works.csv = the 226 rows of main + NEW rows from rows.py; authors.csv likewise."""
import csv, sys, importlib.util
spec = importlib.util.spec_from_file_location('rows', '/tmp/claude-0/s/771318010847/scratchpad/rows.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
B = '/home/user/guess-the-author/build/'
works = list(csv.DictReader(open(B + 'works.csv', encoding='utf-8')))[:226]
fields = ['author_key', 'title', 'pg_ids', 'pub_display', 'pub_note', 'date_status', 'start_marker', 'end_marker', 'form', 'poems']
for w in works:
    w.setdefault('poems', '')
    w['poems'] = w.get('poems') or ''
for r in R.NEW:
    d = dict(zip(['author_key', 'title', 'pg_ids', 'pub_display', 'form', 'poems', 'start_marker', 'end_marker'], r[:8]))
    d['pub_note'] = r[8] if len(r) > 8 else ''
    d['date_status'] = R.STATUS.get(d['title'], '')
    works.append(d)
with open(B + 'works.csv', 'w', encoding='utf-8', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=fields, lineterminator='\r\n'); wr.writeheader()
    for w in works: wr.writerow({k: w.get(k, '') for k in fields})
authors = list(csv.DictReader(open(B + 'authors.csv', encoding='utf-8')))[:110]
afields = list(authors[0].keys())
for a in R.AUTHORS:
    authors.append(dict(zip(afields, a)))
with open(B + 'authors.csv', 'w', encoding='utf-8', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=afields, lineterminator='\r\n'); wr.writeheader()
    for a in authors: wr.writerow(a)
print(len(works), 'works', len(authors), 'authors')
