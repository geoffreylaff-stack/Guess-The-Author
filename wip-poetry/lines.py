import sys
sys.path.insert(0, '/home/user/guess-the-author/build')
import build_excerpts as B
i, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t = B.strip_gutenberg(open(f'/home/user/guess-the-author/build/cache/pg{i}.txt', encoding='utf-8-sig').read()).replace('\r\n', '\n').split('\n')
for k in range(a, min(b, len(t))):
    if t[k].strip(): print(f'{k:6} | {t[k].rstrip()[:100]}')
