"""Check the placed size of every figure PDF: page width and the smallest text size (pt) and fonts embedded."""
import sys, glob
import pymupdf as fitz

floor = 7.0
bad = 0
for p in sorted(glob.glob(sys.argv[1] + "/*.pdf")):
    doc = fitz.open(p)
    pg = doc[0]
    spans = [s for b in pg.get_text("dict")["blocks"] if b["type"] == 0 for l in b["lines"] for s in l["spans"]]
    # math sub/superscripts are set at TeX's 0.7 scale (as in the paper's own body); they are the short spans below the floor
    sizes = [s["size"] for s in spans if not (s["size"] < floor - 0.05 and len(s["text"].strip()) <= 3 and s["size"] >= 0.7 * floor - 0.05)]
    fonts = {f[3] for f in pg.get_fonts()}
    t3 = [f for f in pg.get_fonts() if f[2] == "Type3"]
    w, h = pg.rect.width / 72, pg.rect.height / 72
    mn = min(sizes) if sizes else float("nan")
    ok = mn >= floor - 0.05 and w <= 5.5 + 1e-3 and not t3
    bad += not ok
    print(f"{p}: {w:.2f}x{h:.2f} in, min text {mn:.2f} pt (+{len(spans)-len(sizes)} sub/superscript spans), fonts {sorted(fonts)}, type3 {len(t3)} -> {'ok' if ok else 'CHECK'}")
sys.exit(1 if bad else 0)
