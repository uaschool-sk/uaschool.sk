"""Check the built site against the WordPress export before cutover.

Usage (after `hugo build`):
    python3 -I tools/migrate/check_site.py WordPress.2026-12-08.xml public

Checks that:
- every published WordPress post, page, category and tag address has a file
  in public/ (a real page or a redirect),
- only redirect pages and the old PDF have non-ASCII paths,
- no photo in content/ or assets/ carries EXIF data,
- git tracks none of the export files.
Exits with status 1 if a check fails.
"""

import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import media  # noqa: E402

NS = {"wp": "http://wordpress.org/export/1.2/"}
# Hugo's alias page; --minify drops the attribute quotes.
REDIRECT = re.compile(r'http-equiv="?refresh"? content="?0; ?url=([^"> ]+)')


def old_paths(xml_path):
    root = ET.parse(xml_path).getroot()
    paths = {"/", "/feed/"}
    for it in root.iter("item"):
        if it.findtext("wp:status", namespaces=NS) != "publish":
            continue
        if it.findtext("wp:post_type", namespaces=NS) in ("post", "page"):
            paths.add(unquote(urlparse(it.findtext("link")).path))
        for c in it.findall("category"):
            if c.get("domain") in ("category", "post_tag"):
                base = "category" if c.get("domain") == "category" else "tag"
                paths.add(f"/{base}/{unquote(c.get('nicename'))}/")
    return sorted(paths)


def main(xml_path, public):
    failures = []

    for path in old_paths(xml_path):
        f = os.path.join(public, path.strip("/"), "index.html")
        if not os.path.isfile(f):
            failures.append(f"missing: {path}")
            continue
        with open(f, encoding="utf-8") as fh:
            m = REDIRECT.search(fh.read(2000))
        if m:
            target = urlparse(m.group(1)).path
            if not os.path.isfile(os.path.join(public, target.strip("/"), "index.html")):
                failures.append(f"redirect target missing: {path} -> {target}")
            print(f"redirect  {path} -> {target}")
        else:
            print(f"page      {path}")

    for dirpath, _, files in os.walk(public):
        for name in files:
            full = os.path.join(dirpath, name)
            rel = "/" + os.path.relpath(full, public)
            if rel.isascii():
                continue
            if rel.startswith("/wp-content/uploads/") and rel.endswith(".pdf"):
                continue
            with open(full, encoding="utf-8", errors="replace") as fh:
                if not REDIRECT.search(fh.read(2000)):
                    failures.append(f"non-ASCII path that is not a redirect: {rel}")

    for top in ("content", "assets"):
        for dirpath, _, files in os.walk(top):
            for name in files:
                if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                    p = os.path.join(dirpath, name)
                    if media.has_metadata(p):
                        failures.append(f"EXIF data in {p}")

    tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split()
    for f in tracked:
        if f.endswith((".wpress", ".sql")) or re.match(r"WordPress\..*\.xml$", f) \
                or f.startswith("export/"):
            failures.append(f"export file tracked by git: {f}")

    if failures:
        print("\nFAILED:")
        for f in failures:
            print("  " + f)
        sys.exit(1)
    print("\nAll checks passed.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
