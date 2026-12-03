"""Check each delivered figure PDF against the venue's print requirements: placed at its natural size it is no wider than the text width and its
smallest text is at least MIN_PT. Usage: check_sizes.py FIG.pdf ... ; exits non-zero on a violation."""
import sys, fitz
import style

def check(path):
    doc = fitz.open(path); pg = doc[0]; w = pg.rect.width / 72; small = {}
    for blk in pg.get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            for sp in ln["spans"]:
                if sp["text"].strip(): small[round(sp["size"], 2)] = sp["text"].strip()[:20]
    mn = min(small) if small else None
    ok = w <= style.COL + 0.005 and (mn is None or mn >= style.MIN_PT - 0.01)
    print(f"{'ok ' if ok else 'BAD'} {path}: width {w:.2f} in (limit {style.COL}), smallest text {mn} pt ('{small.get(mn)}')")
    return ok

if __name__ == "__main__":
    sys.exit(0 if all([check(p) for p in sys.argv[1:]]) else 1)
