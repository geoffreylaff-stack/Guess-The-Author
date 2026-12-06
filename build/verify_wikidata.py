"""Cross-check publication years and author life dates against Wikidata.

One SPARQL query looks up every Gutenberg ebook ID in works.csv via Wikidata's
"Project Gutenberg ebook ID" property (P2034). If the matched item is an
edition, we follow "edition or translation of" (P629) to the work itself.
We record the work's earliest publication date (P577) and its author's birth
(P569) and death (P570) years, and write build/wikidata_check.csv for review.

Works with no Wikidata match are reported, not guessed.
"""
import csv, json, pathlib, urllib.parse, urllib.request

ENDPOINT = "https://query.wikidata.org/sparql"
UA = {"User-Agent": "guess-the-author-build/0.1 (non-commercial literature quiz)",
      "Accept": "application/sparql-results+json"}
here = pathlib.Path(__file__).parent

works = list(csv.DictReader(open(here / "works.csv", encoding="utf-8")))
first_id = {w["title"]: w["pg_ids"].split()[0] for w in works}
# Texts kept in build/sources/ ("file:" IDs) have no Gutenberg ID to look up: no match.
all_ids = sorted({i for w in works for i in w["pg_ids"].split() if i.isdigit()}, key=int)

query = """
SELECT ?pg ?work ?workLabel (MIN(YEAR(?pub)) AS ?year) ?authorLabel
       (MIN(YEAR(?born)) AS ?birth) (MIN(YEAR(?died)) AS ?death) WHERE {
  VALUES ?pg { %s }
  ?item wdt:P2034 ?pg .
  OPTIONAL { ?item wdt:P629 ?parent . }
  BIND(COALESCE(?parent, ?item) AS ?work)
  OPTIONAL { ?work wdt:P577 ?pub . }
  OPTIONAL { ?work wdt:P50 ?author .
             OPTIONAL { ?author wdt:P569 ?born . }
             OPTIONAL { ?author wdt:P570 ?died . } }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
GROUP BY ?pg ?work ?workLabel ?authorLabel
""" % " ".join(f'"{i}"' for i in all_ids)

req = urllib.request.Request(ENDPOINT, data=urllib.parse.urlencode({"query": query}).encode(), headers=UA)
with urllib.request.urlopen(req, timeout=120) as r:
    bindings = json.load(r)["results"]["bindings"]

by_pg = {}
for b in bindings:
    by_pg.setdefault(b["pg"]["value"], []).append({k: v["value"] for k, v in b.items()})

rows = []
for w in works:
    hits = by_pg.get(first_id[w["title"]], [])
    # Prefer a hit that has a publication year.
    hits.sort(key=lambda h: ("year" not in h, int(h.get("year", 9999))))
    h = hits[0] if hits else {}
    rows.append({**w,
                 "wd_item": h.get("work", "").rsplit("/", 1)[-1],
                 "wd_title": h.get("workLabel", ""),
                 "wd_year": h.get("year", ""),
                 "wd_author": h.get("authorLabel", ""),
                 "wd_birth": h.get("birth", ""),
                 "wd_death": h.get("death", "")})

with open(here / "wikidata_check.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    wr.writeheader()
    wr.writerows(rows)
print(f"{sum(1 for r in rows if r['wd_year'])}/{len(rows)} works matched with a publication year")
