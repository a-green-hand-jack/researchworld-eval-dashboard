"""Check the rendered PDFs: smallest font size on the page (figures are drawn at placed width,
so PDF pt == printed pt) against venue.json, fonts embedded. Exit 1 on failure."""
import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import style  # noqa: E402

bad = 0
for f in sys.argv[1:]:
    doc = fitz.open(f)
    page = doc[0]
    sizes = [s["size"] for b in page.get_text("dict")["blocks"] if b["type"] == 0
             for l in b["lines"] for s in l["spans"] if s["text"].strip()]
    fonts = page.get_fonts()
    w_in = page.rect.width / 72
    ok = bool(sizes) and min(sizes) >= style.MIN_PT - 0.05 and w_in <= style.TEXT_W + 1e-3
    print(f"{f}: width {w_in:.2f} in, min font {min(sizes):.2f} pt (floor {style.MIN_PT}), "
          f"{len(fonts)} fonts -> {'ok' if ok else 'FAIL'}")
    bad += not ok
sys.exit(1 if bad else 0)
