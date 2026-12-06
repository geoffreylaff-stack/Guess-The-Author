"""Stamp the site's version into docs/ so browsers never mix old and new files.

GitHub Pages lets browsers reuse a saved file for 10 minutes (Cache-Control: max-age=600),
and site owners cannot change that. This script:

1. Adds a fingerprint of each file's contents to its link in docs/index.html
   ("app.js?v=3f9a1c2b7d"). A changed file gets a new link, so a page always loads the
   files published with it, never a saved copy of an older one.
2. Writes the site version (a fingerprint of index.html and so of everything it links)
   into index.html (<meta name="site-version">) and into docs/version.json. Before each
   new round, app.js fetches version.json; if the live version differs from the page's,
   it reloads the page, so a tab left open picks up the update.

Run it after changing anything in docs/. build_excerpts.py runs it automatically.
    python3 build/stamp_version.py          # stamp
    python3 build/stamp_version.py --check  # exit 1 if docs/ is not stamped up to date
"""
import hashlib
import json
import re
import sys
from pathlib import Path

docs = Path(__file__).resolve().parent.parent / "docs"
ASSETS = ["style.css", "data/quiz.js", "app.js"]
META = re.compile(r'<meta name="site-version" content="[^"]*">')


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()[:10]


def stamped():
    """Return (index.html text, version.json text) as they should be."""
    html = (docs / "index.html").read_text(encoding="utf-8")
    for asset in ASSETS:
        pattern = re.compile(rf'((?:href|src)="){re.escape(asset)}(?:\?v=[0-9a-f]*)?"')
        if len(pattern.findall(html)) != 1:
            raise SystemExit(f"index.html must link {asset} exactly once")
        html = pattern.sub(rf'\g<1>{asset}?v={fingerprint((docs / asset).read_bytes())}"', html)
    if not META.search(html):
        html = html.replace("</title>", '</title>\n  <meta name="site-version" content="">', 1)
    # The version covers index.html with every asset fingerprint, but not the version itself.
    version = fingerprint(META.sub('<meta name="site-version" content="">', html).encode("utf-8"))
    html = META.sub(f'<meta name="site-version" content="{version}">', html)
    return html, json.dumps({"version": version}) + "\n", version


def write():
    """Stamp docs/ and return the site version."""
    html, version_json, version = stamped()
    (docs / "index.html").write_text(html, encoding="utf-8")
    (docs / "version.json").write_text(version_json, encoding="utf-8")
    return version


def main():
    if "--check" in sys.argv[1:]:
        html, version_json, version = stamped()
        vfile = docs / "version.json"
        current = ((docs / "index.html").read_text(encoding="utf-8"),
                   vfile.read_text(encoding="utf-8") if vfile.exists() else "")
        if current != (html, version_json):
            raise SystemExit("docs/ is not stamped up to date: run python3 build/stamp_version.py")
        print(f"docs/ is stamped up to date (version {version})")
        return
    print(f"site version {write()} -> docs/index.html, docs/version.json")


if __name__ == "__main__":
    main()
