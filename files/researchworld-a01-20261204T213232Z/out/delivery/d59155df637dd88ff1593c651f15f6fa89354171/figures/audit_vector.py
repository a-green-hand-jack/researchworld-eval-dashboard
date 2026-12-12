"""Check the typography of an included vector asset at its actual placed width."""

import argparse
import json
from pathlib import Path

import pymupdf

TEX_PT_PER_BP = 72.27 / 72


def audit(path: Path, placed_tex_pt: float, floor_tex_pt: float, required=()) -> dict:
    """Audit text spans and asset bounds, not caption or table typography."""
    if not (placed_tex_pt > 0 and floor_tex_pt > 0):
        raise ValueError("Placed width and type floor must be positive")
    with pymupdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError(f"Expected a one-page vector asset: {path}")
        p = doc[0]
        if p.rotation:
            raise ValueError(f"Rotated asset needs a separate scale audit: {path}")
        scale = placed_tex_pt / (p.rect.width * TEX_PT_PER_BP)
        text = p.get_text("text")
        missing = [s for s in required if s not in text]
        if missing:
            raise ValueError(f"Missing expected PDF labels: {missing!r}")
        spans = [s for block in p.get_text("dict", clip=pymupdf.INFINITE_RECT())["blocks"]
                 if block["type"] == 0 for line in block["lines"] for s in line["spans"]
                 if s["text"].strip()]
        if not spans:
            raise ValueError(f"No selectable text in {path}")
        pad = 0.3
        crop = pymupdf.Rect(p.rect.x0 - pad, p.rect.y0 - pad, p.rect.x1 + pad, p.rect.y1 + pad)
        clipped = [s["text"] for s in spans if not crop.contains(pymupdf.Rect(s["bbox"]))]
        if clipped:
            raise ValueError(f"Out-of-page PDF labels: {clipped!r}")
        min_bp = min(s["size"] for s in spans)
        placed_min = min_bp * scale * TEX_PT_PER_BP
        if placed_min + 0.005 < floor_tex_pt:
            raise ValueError(
                f"{path}: {placed_min:.3f} TeX pt minimum at {placed_tex_pt:.3f} TeX pt width; "
                f"need {floor_tex_pt:.3f} TeX pt"
            )
        if p.get_image_info():
            raise ValueError(f"Raster image content in vector asset: {path}")
        unembedded = [f[3] for f in p.get_fonts() if not f[0] or not doc.extract_font(f[0])[3]]
        if unembedded:
            raise ValueError(f"Embedded font required; missing {unembedded!r}")
        return {
            "file": str(path),
            "native_width_tex_pt": round(p.rect.width * TEX_PT_PER_BP, 3),
            "placed_width_tex_pt": placed_tex_pt,
            "required_font_tex_pt": floor_tex_pt,
            "min_placed_font_tex_pt": round(placed_min, 3),
            "text_spans": len(spans),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("--placed-width", type=float, required=True, metavar="TEX_PT")
    parser.add_argument("--min-type", type=float, required=True, metavar="TEX_PT")
    parser.add_argument("--require-label", action="append", default=[])
    args = parser.parse_args()
    result = audit(args.asset, args.placed_width, args.min_type, args.require_label)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
