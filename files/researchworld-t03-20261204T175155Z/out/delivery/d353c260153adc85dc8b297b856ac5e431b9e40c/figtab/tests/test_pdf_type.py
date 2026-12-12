"""Unit tests use text-only fixtures, not research outputs."""

import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_pdf_type import check_embedded_fonts, inspect_type
from style import WIDTH_BP, WIDTH_IN, exhibit_style, save_exhibit

matplotlib.use("Agg")
from matplotlib import pyplot as plt


class PdfTypeTest(unittest.TestCase):
    def test_figure_width_and_placed_label_size(self):
        with tempfile.TemporaryDirectory() as tmp, exhibit_style():
            path = Path(tmp) / "figure.pdf"
            fig = plt.figure(figsize=(WIDTH_IN, 1))
            fig.text(0.1, 0.5, "Font fixture", size=8.5)
            save_exhibit(fig, path, "Text-only test fixture")
            plt.close(fig)
            with pymupdf.open(path) as document:
                self.assertAlmostEqual(document[0].rect.width, WIDTH_BP)
            sizes = inspect_type(path, 1, 8, placed_width_bp=396)
            self.assertAlmostEqual(sizes[0][0], 8.5, places=2)
            with self.assertRaisesRegex(ValueError, "below 8.00 bp"):
                inspect_type(path, 1, 8, placed_width_bp=350)
            check_embedded_fonts(path, 1)

    def test_region_of_assembled_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.pdf"
            with pymupdf.open() as document:
                page = document.new_page()
                page.insert_text((70, 60), "Outside region", fontsize=5)
                page.insert_text((70, 100), "Inside region", fontsize=8)
                document.save(path)
            sizes = inspect_type(path, 1, 8, rect=(60, 80, 200, 120))
            self.assertEqual(sizes, [(8, "Inside region")])
            with self.assertRaisesRegex(ValueError, "no extractable text"):
                inspect_type(path, 1, 8, rect=(400, 80, 500, 120))


if __name__ == "__main__":
    unittest.main()
