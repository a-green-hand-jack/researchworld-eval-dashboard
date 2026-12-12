"""Check placed vector labels in *an existing system-built manuscript PDF*.

This does not build a paper. Geometry/text checks complement visual inspection
of print pages, including native tables, captions, float order, and page breaks.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass(frozen=True)
class Label:
    text: str
    font: str
    point_size: float
    x: float
    y: float


def _labels(page):
    return [Label(s['text'], s['font'].split('+')[-1], s['size'], *s['origin'])
            for b in page.get_text('dict')['blocks'] if 'lines' in b
            for line in b['lines'] for s in line['spans'] if s['text'].strip()]


def _locate(asset, pages, tolerance=.35):
    """Match each source label's font/text/origin after a common uniform transform."""
    counts = Counter((s.text, s.font) for s in asset)
    anchor = max((s for s in asset if counts[s.text, s.font] == 1), key=lambda s: len(s.text))
    matches = []
    best = 0
    for page_num, labels in enumerate(pages, start=1):
        lookup = defaultdict(list)
        for s in labels:
            lookup[s.text, s.font].append(s)
        for candidate in lookup[anchor.text, anchor.font]:
            scale = candidate.point_size / anchor.point_size
            dx, dy = candidate.x - scale*anchor.x, candidate.y - scale*anchor.y
            placed = []
            for label in asset:
                x, y = label.x*scale + dx, label.y*scale + dy
                for hit in lookup[label.text, label.font]:
                    if (abs(hit.x-x) < tolerance and abs(hit.y-y) < tolerance
                            and abs(hit.point_size-label.point_size*scale) < .05):
                        placed.append(hit)
                        break
            best = max(best, len(placed))
            if len(placed) == len(asset):
                matches.append((page_num, scale, min(s.point_size for s in placed)))
    if not matches:
        raise ValueError(f'Could not match the expected labels (best {best}/{len(asset)}). '
                         'Inspect the placed asset, text extraction, and source commit.')
    return matches


def audit(manuscript_pdf, asset_pdf):
    """Report page number, effective placed width in inches and min PDF pt."""
    with pymupdf.open(manuscript_pdf) as main, pymupdf.open(asset_pdf) as asset:
        if len(asset) != 1:
            raise ValueError('The asset must be a single figure sheet.')
        page = asset[0]
        labels = _labels(page)
        if not labels:
            raise ValueError('No extractable vector labels in source asset.')
        return [(n, scale*page.rect.width/72, size)
                for n, scale, size in _locate(labels, [_labels(p) for p in main])]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manuscript', type=Path)
    cli.add_argument('assets', type=Path, nargs='+')
    cli.add_argument('--min-font', type=float, default=8,
                     help='reading-scale threshold in PDF points (default: 8)')
    cli.add_argument('--expect-width', type=float, default=5.5,
                     help='target placed width in inches (default: 5.5)')
    args = cli.parse_args()
    failed = False
    for asset in args.assets:
        try:
            for page, width, size in audit(args.manuscript, asset):
                print(f'{asset.name}: p. {page}, {width:.3f} in, min {size:.2f} PDF pt')
                failed |= size < args.min_font-.01 or abs(width-args.expect_width) > .01
        except ValueError as e:
            print(f'{asset.name}: {e}')
            failed = True
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
