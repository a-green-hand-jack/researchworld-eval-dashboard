"""Check placed font sizes in vector figure PDFs without building LaTeX.

For the system-built manuscript, inspect the actual page at reading scale in
addition to this asset-level check; caption and table sizing live in LaTeX.
"""

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz


@dataclass(frozen=True)
class FigureCheck:
    native_width_bp: float
    placed_width_bp: float
    smallest_type_bp: float
    issues: tuple[str, ...]


def check_figure(pdf: Path, *, placed_width_bp: float, type_floor_bp: float) -> FigureCheck:
    for arg in (placed_width_bp, type_floor_bp):
        if not math.isfinite(arg) or arg <= 0:
            raise ValueError('placement width and type floor must be finite and positive')
    with fitz.open(pdf) as doc:
        if len(doc) != 1:
            raise ValueError(f'{pdf}: expected a one-page vector asset')
        page = doc[0]
        if page.rotation != 0:
            raise ValueError(f'{pdf}: figure page is rotated')
        bounds = page.rect
        scale = placed_width_bp / bounds.width
        smallest = math.inf
        issues = []
        # Use unbounded extraction so spans partly outside the media box also
        # get checked. PyMuPDF get_text() otherwise clips to the visible page.
        content = page.get_text('dict', clip=fitz.INFINITE_RECT())
        for block in content['blocks']:
            for line in block.get('lines', []):
                for span in line['spans']:
                    words = span['text'].strip()
                    if not words:
                        continue
                    size = scale * span['size']
                    smallest = min(smallest, size)
                    if size + 0.03 < type_floor_bp:
                        issues.append(f'{words!r}: {size:.2f} bp at placement; needs '
                                      f'{type_floor_bp:g} bp')
                    # Bounding boxes include ascender/descender allowance. A
                    # tiny tolerance avoids flagging roundoff along page edges.
                    safe = bounds + (-0.15, -0.15, 0.15, 0.15)
                    if not safe.contains(fitz.Rect(span['bbox'])):
                        issues.append(f'{words!r}: text bounding box extends past page edge')
        if not math.isfinite(smallest):
            issues.append('no searchable text spans; check for outlined or rasterized text')
        return FigureCheck(bounds.width, placed_width_bp, smallest, tuple(issues))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--placed-width-bp', type=float, required=True)
    parser.add_argument('--type-floor-bp', type=float, required=True)
    parser.add_argument('figures', type=Path, nargs='+')
    args = parser.parse_args()
    fail = False
    for pdf in args.figures:
        check = check_figure(pdf, placed_width_bp=args.placed_width_bp,
                             type_floor_bp=args.type_floor_bp)
        print(f'{pdf}: placed {check.native_width_bp:g} → {check.placed_width_bp:g} bp; '
              f'least text size {check.smallest_type_bp:.2f} bp')
        for issue in check.issues:
            print(f'  {issue}')
        fail |= bool(check.issues)
    raise SystemExit(int(fail))


if __name__ == '__main__':
    main()
