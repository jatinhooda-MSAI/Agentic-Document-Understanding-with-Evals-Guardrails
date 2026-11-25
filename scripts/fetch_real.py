"""Download the real drawings listed in data/real/manifest.yaml into data/real/raw/<id>/drawing.pdf.

Downloads are untrusted files: they go into their own folder, are only ever opened by PyMuPDF,
and data/real/raw/ is gitignored. Only drawings marked `commit: yes` may be committed, with their
license notice.

    python scripts/fetch_real.py            # all
    python scripts/fetch_real.py real-jea-vfd
"""

from __future__ import annotations

import sys
import urllib.request
from datetime import date
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "real"


def page_range(spec: str, n: int) -> list[int]:
    if spec in (None, "all"):
        return list(range(n))
    a, _, b = str(spec).partition("-")
    return list(range(int(a) - 1, int(b or a)))


def fetch(entry: dict) -> None:
    out = REAL / "raw" / entry["id"]
    out.mkdir(parents=True, exist_ok=True)
    src = out / "source.pdf"
    if not src.exists():
        req = urllib.request.Request(entry["url"], headers={"User-Agent": "Mozilla/5.0 (research fetch)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        if not body.startswith(b"%PDF"):  # bot-check / error pages come back as HTML; don't cache them
            raise ValueError("server did not return a PDF (likely a bot check)")
        src.write_bytes(body)
    doc = pymupdf.open(src)
    keep = page_range(entry.get("pages", "all"), len(doc))
    sub = pymupdf.open()
    for i in keep:
        sub.insert_pdf(doc, from_page=i, to_page=i)
    sub.save(out / "drawing.pdf")
    (out / "SOURCE.txt").write_text(f"url: {entry['url']}\nlicense: {entry['license']}\n"
                                    f"retrieved: {date.today().isoformat()}\npages: {entry.get('pages', 'all')}\n")
    print(f"{entry['id']}: {len(keep)} page(s) -> {out / 'drawing.pdf'}")


def main(ids: list[str]) -> None:
    entries = yaml.safe_load((REAL / "manifest.yaml").read_text())["drawings"]
    for e in entries:
        if ids and e["id"] not in ids:
            continue
        try:
            fetch(e)
        except Exception as ex:  # keep going; some public sites block scripted downloads
            print(f"{e['id']}: failed ({ex}); download it by hand into data/real/raw/{e['id']}/source.pdf")


if __name__ == "__main__":
    main(sys.argv[1:])
