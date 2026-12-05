import csv, sys, re
cat=[r for r in csv.DictReader(open('pg_catalog.csv',encoding='utf-8')) if r['Language']=='en' and r['Type']=='Text']
for q in sys.argv[1:]:
    a,_,t=q.partition('|')
    hits=[r for r in cat if a.lower() in r['Authors'].lower() and t.lower() in r['Title'].lower().replace('\n',' ')]
    print(f"## {q}: {len(hits)}")
    for r in hits[:8]: print('  ',r['Text#'],'|',r['Title'].replace('\n',' ')[:80],'|',r['Authors'][:70])
