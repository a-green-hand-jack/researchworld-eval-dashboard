"""Smallest text size, widths and fonts of the figure PDFs given as arguments (PyMuPDF)."""
import sys

import fitz

bad = 0
for path in sys.argv[1:]:
    doc = fitz.open(path)
    page = doc[0]
    sizes = [s["size"] for b in page.get_text("dict")["blocks"] if b["type"] == 0 for l in b["lines"] for s in l["spans"]]
    fonts = {f[3] for f in page.get_fonts()}
    types = {f[2] for f in page.get_fonts()}
    print(f"{path.split('/')[-1]:34s} {page.rect.width / 72:.2f} x {page.rect.height / 72:.2f} in, min text {min(sizes):.2f} pt, "
          f"max {max(sizes):.2f} pt, font types {sorted(types)}")
    if min(sizes) < 6.95 or "Type3" in types:
        bad += 1
sys.exit(bad)
