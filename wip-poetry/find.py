"""find.py ID REGEX [MAX] [CONTEXT]: matches in the stripped text, with position (% of lines)."""
import sys, re
sys.path.insert(0, '/home/user/guess-the-author/build')
import build_excerpts as B
i, pat = sys.argv[1], re.compile(sys.argv[2])
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 20
ctx = int(sys.argv[4]) if len(sys.argv) > 4 else 0
t = B.strip_gutenberg(open(f'/home/user/guess-the-author/build/cache/pg{i}.txt', encoding='utf-8-sig').read()).replace('\r\n', '\n')
lines = t.split('\n')
n = 0
for k, l in enumerate(lines):
    if pat.search(l):
        print(f'{k:6} {100*k//len(lines):3}% | {l.rstrip()[:100]}')
        for c in range(1, ctx + 1):
            if k + c < len(lines): print(f'{"":6}      | {lines[k+c].rstrip()[:100]}')
        n += 1
        if n >= mx: break
print(f'-- {len(lines)} lines')
