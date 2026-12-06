"""Download plain-text eBooks listed in works.csv from a Project Gutenberg mirror.

Gutenberg's robot-access policy forbids automated access to www.gutenberg.org
itself but permits mirrors; we use the PGLAF mirror and wait between requests.
Files are cached in build/cache/ (git-ignored) and never re-downloaded.
Also fetches the Gutenberg catalog CSV (used to look up IDs and author dates).
"""
import csv, pathlib, time, urllib.error, urllib.request

MIRROR = "https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.txt"
DELAY_SECONDS = 2
# Some books are missing from the mirror's cache/ tree. Its main tree keeps them at
# 1/4/7/1473/1473-0.txt (UTF-8), 1473-8.txt (Latin-1) or 1473.txt (ASCII or Latin-1).
TREE = "https://gutenberg.pglaf.org/{dirs}/{id}/{id}{suffix}.txt"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "guess-the-author-build/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def download(pg_id):
    """The ebook's text, decoded, from the cache tree or else the main tree."""
    try:
        return fetch(MIRROR.format(id=pg_id)).decode("utf-8")
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
    dirs = "/".join(pg_id[:-1]) if len(pg_id) > 1 else "0"
    for suffix, encoding in (("-0", "utf-8"), ("-8", "latin-1"), ("", "latin-1")):
        time.sleep(DELAY_SECONDS)
        try:
            raw = fetch(TREE.format(dirs=dirs, id=pg_id, suffix=suffix))
        except urllib.error.HTTPError as err:
            if err.code == 404:
                continue
            raise
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode(encoding)
    raise SystemExit(f"ebook {pg_id} not found on the mirror")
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

# Every work must have been written and first published in English: no translations.
# The catalog records each ebook's language and, for translations, a "[Translator]" credit.
cat = {r["Text#"]: r for r in csv.DictReader(open(catalog, encoding="utf-8"))}
ids, problems = [], []
for row in csv.DictReader(open(here / "works.csv", encoding="utf-8")):
    for pg_id in row["pg_ids"].split():
        if pg_id.startswith("file:"):
            # A text not on Gutenberg, kept in the repository (see build/sources/README.md).
            if not (here / "sources" / pg_id[5:]).exists():
                problems.append(f"{row['title']}: build/sources/{pg_id[5:]} is missing")
            continue
        entry = cat.get(pg_id)
        if entry is None:
            problems.append(f"{row['title']}: ebook {pg_id} is not in the catalog")
        elif entry["Language"] != "en" or "Translator" in entry["Authors"]:
            problems.append(f"{row['title']}: ebook {pg_id} is a translation or not in English "
                            f"({entry['Language']}; {entry['Authors']})")
        ids.append(pg_id)
if problems:
    raise SystemExit("Not downloaded:\n  " + "\n  ".join(problems))

for pg_id in ids:
    dest = cache / f"pg{pg_id}.txt"
    if dest.exists():
        continue
    dest.write_text(download(pg_id), encoding="utf-8")
    print("fetched", pg_id, dest.stat().st_size)
    time.sleep(DELAY_SECONDS)
