"""Type and geometry fixtures only; not study values or result displays."""

from pathlib import Path
import tempfile
import unittest

import pymupdf

from presentation.check_pdf import check_pdf


class FigurePreflightTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.asset = Path(temp.name) / "asset.pdf"
        self.manuscript = Path(temp.name) / "placement.pdf"
        self.anchor = "Distinct fixture heading"
        with pymupdf.open() as source:
            figure = source.new_page(width=396, height=144)
            figure.insert_text((30, 26), self.anchor, fontsize=12)
            figure.insert_text((30, 48), "Fixture small text", fontsize=9)
            source.save(self.asset)
            with pymupdf.open() as destination:
                page = destination.new_page(width=612, height=792)
                page.show_pdf_page(pymupdf.Rect(72, 100, 270, 172), source, 0)
                destination.save(self.manuscript)

    def test_native_placement(self) -> None:
        result = check_pdf(self.asset, min_tex_pt=9, width_in=5.5)
        self.assertEqual(result.smallest_text, "Fixture small text")
        self.assertAlmostEqual(result.min_tex_pt, 9.03375)

    def test_detects_smaller_placement(self) -> None:
        result = check_pdf(
            self.asset, min_tex_pt=4, manuscript_path=self.manuscript, anchors=(self.anchor,)
        )
        self.assertEqual(result.manuscript_pages, (1,))
        self.assertAlmostEqual(result.placement_width_in, 2.75)
        with self.assertRaisesRegex(ValueError, "only 4.52 TeX pt"):
            check_pdf(self.asset, min_tex_pt=8, manuscript_path=self.manuscript, anchors=(self.anchor,))

    def test_anchor_must_be_exact(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly one full span"):
            check_pdf(self.asset, min_tex_pt=4, manuscript_path=self.manuscript, anchors=("fixture",))

    def test_outside_crop(self) -> None:
        with pymupdf.open() as source:
            figure = source.new_page(width=396, height=144)
            figure.insert_text((370, 26), "Outside the plot crop", fontsize=12)
            path = self.asset.parent / "offset.pdf"
            source.save(path)
        with self.assertRaisesRegex(ValueError, "outside the figure crop"):
            check_pdf(path, min_tex_pt=4, width_in=5.5)


if __name__ == "__main__":
    unittest.main()
