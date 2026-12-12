"""Stress the horizontal forest at native NeurIPS column width; not a proof."""

from pathlib import Path
import tempfile
import unittest

import pymupdf

from render_forest import render
from study_layout import COLUMN_BP, PLOT_FONT_BP, forest_layout, practical_axes, practical_rows
from test_render_forest import fixture


def practical_fixture():
    spec = fixture()
    underlying = next(iter(spec["panels"].values()))
    prototype = spec["marks"][0]
    rows = list(practical_rows())
    spec.update(layout=forest_layout(183), marks=[], panels={})
    for panel, axis in practical_axes().items():
        series = {**underlying["series"]["paired"], "points": [r["point"] for r in rows]}
        spec["panels"][panel] = {**underlying, **axis, "series": {"paired": series}, "rows": rows}
        for i, row in enumerate(rows):
            magnitude = 0.3 * i if panel == "mae" else 0.8 * i
            val = (-1 if i % 2 else 1) * magnitude
            spec["marks"].append({**prototype, "panel": panel, "point": row["point"],
                                  "estimate": val, "lower": val - 0.1, "upper": val + 0.4})
    return spec


class TestNeurIPSGeometry(unittest.TestCase):
    def test_practical_figure_native_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            render(practical_fixture(), out, "geometry-fixture")
            with pymupdf.open(out / "geometry-fixture.pdf") as doc:
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, COLUMN_BP, places=2)
                self.assertAlmostEqual(page.rect.height, 183, places=2)
                text = page.get_text()
                for token in ("ARC Challenge", "Macro · 50 items", "Macro · 100 items", "MATH (OpenLLM)",
                              "(a) Score error", "(b) Ranking error"):
                    self.assertIn(token, text)
                spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", [])
                         for s in line["spans"]]
                for span in spans:
                    self.assertGreaterEqual(span["size"], PLOT_FONT_BP - 0.01)
                    self.assertTrue(page.rect.contains(pymupdf.Rect(span["bbox"])), span["text"])
                for font in page.get_fonts():
                    self.assertNotEqual(font[2], "Type3")


if __name__ == "__main__":
    unittest.main()
