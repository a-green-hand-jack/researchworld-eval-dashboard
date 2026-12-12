"""Geometry and typography fixtures; not study data or result figures."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

from check_sizes import compose, inspect_asset, minimum_scale, placements
from style import LogicalBand, draw_band, paper_style, save_pdf


class GeometryTest(unittest.TestCase):
    def test_matrix_chain(self):
        rotate_and_scale = (0., 2., -3., 0., 0., 0.)
        translate = (1., 0., 0., 1., 4., 2.)
        result = compose(rotate_and_scale, translate)
        self.assertEqual(result, (0., 2., -3., 0., -6., 8.))
        self.assertAlmostEqual(minimum_scale(result), 2.)

    def test_reject_ambiguous_bounds(self):
        for lo, hi in ((None, None), (2, 1), (0, float("inf")), (float("nan"), 2)):
            with self.subTest(lo=lo, hi=hi), self.assertRaises(ValueError):
                LogicalBand(lo, hi)

    def test_vector_and_placed_sizes(self):
        with TemporaryDirectory() as tmp, paper_style():
            source = Path(tmp) / "display.pdf"
            target = Path(tmp) / "geometry-fixture.pdf"
            fig, ax = plt.subplots(figsize=(5.5, 2.))
            try:
                ax.set_xlim(-3, 3)
                ax.set_ylim(0, 5)
                for y, band in enumerate((LogicalBand(0, 0), LogicalBand(-1, 1),
                                          LogicalBand(None, 1), LogicalBand(0, None)), 1):
                    draw_band(ax, y, band)
                with self.assertRaises(ValueError):
                    draw_band(ax, 1, LogicalBand(1, 4))
                ax.set_xlabel("Searchable axis text")
                save_pdf(fig, source)
            finally:
                plt.close(fig)
            asset = inspect_asset(source)
            self.assertEqual(asset.width_bp, 396.)
            self.assertAlmostEqual(asset.min_size_bp, 9.)
            with pymupdf.open(source) as src, pymupdf.open() as dest:
                pg = dest.new_page()
                pg.show_pdf_page(pymupdf.Rect(30, 12, 228, 84), src, 0)
                pg.show_pdf_page(pymupdf.Rect(30, 100, 426, 244), src, 0)
                dest.save(target)
            self.assertEqual(placements(target, [asset])[asset.name],
                             [(1, .5, "content"), (1, 1., "content")])


if __name__ == "__main__":
    unittest.main()
