"""Download plain-text eBooks listed in works.csv from a Project Gutenberg mirror.

Gutenberg's robot-access policy forbids automated access to www.gutenberg.org
itself but permits mirrors; we use the PGLAF mirror and wait between requests.
Files are cached in build/cache/ (git-ignored) and never re-downloaded.
Also fetches the Gutenberg catalog CSV (used to look up IDs and author dates).
"""
import csv, pathlib, time, urllib.request

MIRROR = "https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.txt"
DELAY_SECONDS = 2
here = pathlib.Path(__file__).parent
cache = here / "cache"
cache.mkdir(exist_ok=True)

# The machine-readable catalog is an explicitly permitted download (robot-access policy).
CATALOG_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"
catalog = here / "pg_catalog.csv"
if not catalog.exists():
    req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "guess-the-author-build/0.1"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        catalog.write_bytes(resp.read())
    print("fetched catalog", catalog.stat().st_size)

ids = []
for row in csv.DictReader(open(here / "works.csv", encoding="utf-8")):
    ids += row["pg_ids"].split()

for pg_id in ids:
    dest = cache / f"pg{pg_id}.txt"
    if dest.exists():
        continue
    req = urllib.request.Request(MIRROR.format(id=pg_id), headers={"User-Agent": "guess-the-author-build/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())
    print("fetched", pg_id, dest.stat().st_size)
    time.sleep(DELAY_SECONDS)
