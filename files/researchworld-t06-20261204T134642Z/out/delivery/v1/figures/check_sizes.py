"""Measure vector-figure label sizes at an intended width or in a built PDF.

The built-PDF check follows PDF Form transforms; it does not compile LaTeX.
Clipping, glyph collisions and table typography also need visual review.
"""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from math import sqrt
from pathlib import Path
import sys

import pymupdf
from pypdf import PdfReader
from pypdf.generic import ContentStream

TEX_PT_PER_BP = 72.27 / 72.0
IDENTITY = (1., 0., 0., 1., 0., 0.)


def compose(outer, inner):
    """Compose PDF affine matrices, applying inner then outer."""
    a, b, c, d, e, f = outer
    g, h, i, j, k, l = inner
    return (a*g + c*h, b*g + d*h, a*i + c*j, b*i + d*j,
            a*k + c*l + e, b*k + d*l + f)


def minimum_scale(matrix):
    """Smallest singular value: conservative for transformed label text."""
    a, b, c, d, _, _ = matrix
    frobenius_sq = a*a + b*b + c*c + d*d
    det = abs(a*d - b*c)
    if not det:
        return 0.
    largest = sqrt((frobenius_sq + sqrt(max(0., frobenius_sq**2 - 4*det**2))) / 2)
    return det / largest


def _digest(content):
    return sha256(content.strip()).digest()


@dataclass(frozen=True)
class Asset:
    name: str
    digest: bytes
    width_bp: float
    min_size_bp: float
    example: str


def inspect_asset(path):
    """Read an unrotated, single-page, searchable vector figure."""
    path = Path(path)
    with pymupdf.open(path) as doc:
        if len(doc) != 1 or doc[0].rotation:
            raise ValueError(f"{path}: expected one unrotated page")
        page = doc[0]
        if page.rect != page.mediabox or page.cropbox != page.mediabox:
            raise ValueError(f"{path}: expected matching MediaBox and CropBox at origin")
        if page.get_image_info():
            raise ValueError(f"{path}: contains a raster image")
        content = page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)
        spans = [(float(span["size"]), span["text"].strip())
                 for block in content["blocks"] for line in block.get("lines", [])
                 for span in line["spans"] if span["text"].strip()]
        if not spans:
            raise ValueError(f"{path}: no extractable labels")
        size, example = min(spans)
        page_pdf = PdfReader(path).pages[0]
        if float(page_pdf.get("/UserUnit", 1)) != 1:
            raise ValueError(f"{path}: expected figure coordinates in PDF bp")
        return Asset(path.name, _digest(page_pdf.get_contents().get_data()),
                     page.rect.width, size, example)


def forms(content, resources, matrix, pdf, ancestry=()):
    """Walk drawn Form XObjects (including wrappers and repeated placements)."""
    stack = []
    if hasattr(resources, "get_object"):
        resources = resources.get_object()
    xobjects = resources["/XObject"] if "/XObject" in resources else {}
    for operands, operator in content.operations:
        if operator == b"q":
            stack.append(matrix)
        elif operator == b"Q":
            matrix = stack.pop()
        elif operator == b"cm":
            matrix = compose(matrix, tuple(map(float, operands)))
        elif operator == b"Do" and operands[0] in xobjects:
            form = xobjects[operands[0]].get_object()
            if form.get("/Subtype") != "/Form":
                continue
            ref = form.indirect_reference
            ident = (ref.idnum, ref.generation) if ref is not None else id(form)
            if ident in ancestry:
                raise ValueError("recursive Form XObject")
            local = compose(matrix, tuple(map(float, form.get("/Matrix", IDENTITY))))
            yield form, local
            yield from forms(ContentStream(form, pdf), form.get("/Resources", resources),
                             local, pdf, ancestry + (ident,))


def placements(pdf_path, assets):
    """Return every recognized asset placement with page, scale and match basis.

    Prefer decoded content equality. PDFTeX may modify the stream; its embedded
    source filename is a fallback. A filename match does not check the asset
    version, so the caller must use the assets from the PDF's built-from commit.
    """
    pdf = PdfReader(pdf_path)
    by_digest = {asset.digest: asset.name for asset in assets}
    found = {asset.name: [] for asset in assets}
    if len(by_digest) != len(found) or len(found) != len(assets):
        raise ValueError("assets must have distinct names and content streams")
    for idx, page in enumerate(pdf.pages, start=1):
        content = page.get_contents()
        if content is None:
            continue
        unit = float(page.get("/UserUnit", 1))
        for form, matrix in forms(content, page.get("/Resources", {}), IDENTITY, pdf):
            name = by_digest.get(_digest(form.get_data()))
            method = "content"
            if name is None:
                name = Path(str(form.get("/PTEX.FileName", ""))).name
                method = "filename"
            if name in found:
                found[name].append((idx, minimum_scale(matrix) * unit, method))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figures", nargs="+", type=Path)
    parser.add_argument("--min-tex-pt", required=True, type=float)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--document", type=Path, help="system-built PDF at the supplied assets' revision")
    source.add_argument("--placed-width-in", type=float, help="preflight assuming one inclusion width")
    args = parser.parse_args()
    if args.min_tex_pt <= 0 or (args.placed_width_in is not None and args.placed_width_in <= 0):
        parser.error("size and width must be positive")
    assets = [inspect_asset(path) for path in args.figures]
    if args.document:
        found = placements(args.document, assets)
    else:
        found = {a.name: [(None, args.placed_width_in * 72 / a.width_bp, "assumed width")] for a in assets}
    failed = False
    for asset in assets:
        if not found[asset.name]:
            print(f"FAIL {asset.name}: placement not recognized", file=sys.stderr)
            failed = True
        for pg, scale, method in found[asset.name]:
            size = scale * asset.min_size_bp * TEX_PT_PER_BP
            ok = size + 0.01 >= args.min_tex_pt  # roundoff in PDF numeric operands
            failed |= not ok
            where = f"page {pg}, " if pg is not None else ""
            print(f"{'OK' if ok else 'FAIL'} {asset.name} ({where}{method}, scale {scale:.4f}): "
                  f"min {size:.3f} TeX pt ({asset.example!r})")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
