"""Check a figure PDF: embedded non-Type-3 fonts, smallest text size, page size (in)."""
import sys, pymupdf as fitz

def check(path, min_pt=7.0):
    doc = fitz.open(path)
    page = doc[0]
    sizes = [round(s["size"], 2) for b in page.get_text("dict")["blocks"] if b["type"] == 0
             for l in b["lines"] for s in l["spans"] if s["text"].strip()]
    fonts = {f[2] for p in doc for f in p.get_fonts()}
    ok = bool(sizes) and min(sizes) >= min_pt - 0.05 and "Type3" not in fonts
    return dict(file=path, w_in=round(page.rect.width / 72, 2), h_in=round(page.rect.height / 72, 2),
                min_pt=min(sizes) if sizes else None, fonts=sorted(fonts), ok=ok)

if __name__ == "__main__":
    res = [check(p) for p in sys.argv[1:]]
    for r in res: print(r)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
