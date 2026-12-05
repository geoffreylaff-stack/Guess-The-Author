import sys, pathlib, time
src = open('/home/user/guess-the-author/build/fetch_texts.py').read().split('here = pathlib')[0]
ns = {}; exec(src, ns)
for i in sys.argv[1:]:
    p = pathlib.Path(f'/home/user/guess-the-author/build/cache/pg{i}.txt')
    if p.exists(): continue
    p.write_text(ns['download'](i), encoding='utf-8'); print('fetched', i, p.stat().st_size); time.sleep(2)
