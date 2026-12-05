"""front.py N ID...  : first N nonblank lines (stripped of the PG header) with indentation shown."""
import sys, re
sys.path.insert(0, '/home/user/guess-the-author/build')
import build_excerpts as B
n = int(sys.argv[1])
for i in sys.argv[2:]:
    t = B.strip_gutenberg(open(f'/home/user/guess-the-author/build/cache/pg{i}.txt', encoding='utf-8-sig').read()).replace('\r\n', '\n')
    lines = [l for l in t.split('\n') if l.strip()]
    print(f'===== {i}  ({len(lines)} nonblank lines)')
    for l in lines[:n]:
        print('   ', l.rstrip()[:90])
