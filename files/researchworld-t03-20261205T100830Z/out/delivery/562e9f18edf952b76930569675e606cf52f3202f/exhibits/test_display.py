"""Presentation checks with test-only inputs (not study observations)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import matplotlib as mpl
from matplotlib.figure import Figure
import pymupdf

from display import Estimate, figure_style, format_value, point_interval, save_pdf, tex_escape


class DisplayTest(unittest.TestCase):
    def test_missing_zero_small_signed(self):
        self.assertEqual(format_value(None, unit="percent", tex=True), r"\textemdash{}")
        self.assertEqual(format_value(-0.0, unit="pp", tex=True), "0")
        self.assertEqual(format_value(0.0, unit="percent"), "0")
        self.assertEqual(format_value(-0.000003, unit="pp", tex=True), r"$-3\times 10^{-4}$")
        self.assertEqual(format_value(0.000003, unit="pp", signed=True), "+3 × 10⁻⁴")
        self.assertEqual(format_value(0.0589, unit="percent", tex=True), "$5.89$")
        with self.assertRaises(ValueError):
            format_value(float("nan"))

    def test_literals_and_interval_validation(self):
        self.assertEqual(tex_escape("R&D (25%, raw_score)"), r"R\&D (25\%, raw\_score)")
        with self.assertRaises(ValueError):
            Estimate(None, 0.0, 0.0, "test interval")
        with self.assertRaises(ValueError):
            Estimate(0.2, 0.3, 0.1, "test interval")
        self.assertEqual(Estimate(0.0, 0.0, 0.0, "test interval").point, 0.0)

    def test_rendered_interval_width_and_labels(self):
        with mpl.rc_context(figure_style(9)):
            fig = Figure(figsize=(3.2, 1.8), layout="constrained")
            ax = fig.subplots()
            point_interval(ax, 2, Estimate(0.003, 0.002, 0.006, "test interval"), color="black")
            point_interval(ax, 1, Estimate(0, 0, 0, "test interval"), color="black")
            point_interval(ax, 0, Estimate(None), color="black")
            self.assertEqual(len(ax.lines), 6)  # No glyph for the missing value.
            self.assertEqual(ax.lines[2].get_xdata().tolist(), [0.003])
            self.assertEqual(ax.lines[5].get_xdata().tolist(), [0])
            ax.set_yticks([0, 1, 2], ["Undefined", "Exact zero", "Small positive"])
            ax.set_xlabel("Risk among displayed reasons")
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "test-only.pdf"
                save_pdf(fig, path)
                with pymupdf.open(path) as doc:
                    page = doc[0]
                    self.assertAlmostEqual(page.rect.width, 3.2 * 72, places=4)
                    for label in ("Undefined", "Exact zero", "Small positive", "Risk among displayed reasons"):
                        rects = page.search_for(label)
                        self.assertEqual(len(rects), 1, label)
                        self.assertTrue(page.rect.contains(rects[0]), label)
                    spans = [s for b in page.get_text("dict")["blocks"]
                             for line in b.get("lines", []) for s in line["spans"]]
                    self.assertGreaterEqual(min(s["size"] for s in spans), 8.99)


if __name__ == "__main__":
    unittest.main()
