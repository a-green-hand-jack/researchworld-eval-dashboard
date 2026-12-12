"""Structural renderer tests; invented fixtures stay in temporary test directories."""
import tempfile
import unittest
from pathlib import Path

import pymupdf

from presentation.check_pdf import check_page
from presentation.figures import primary_figure, risk_figure


class PresentationTests(unittest.TestCase):
    def test_contrast_labels_intervals_and_font_size(self):
        labels = [f"Matrix {i}" for i in range(7)]
        values = dict(zip(labels, [.0, -1, 6, -3, 2.2, None, 9]))
        panel = {
            "margin_pp": .5,
            "benchmarks": values,
            "macro": {
                "estimate_pp": 2,
                "group_interval_pp": [-2, 6],
                "mc_expanded_interval_pp": [-2.1, 6.1],
            },
        }
        data = {"benchmarks": labels, "score_rmse": panel, "near_order_error": panel}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contrast.pdf"
            primary_figure(data, path, width_in=6.75, min_pt=8.5)
            with pymupdf.open(path) as doc:
                page = doc[0]
                text = page.get_text()
                for label in (*labels, "Equal-weight mean", "Score RMSE", "Near-tie order error", "n/a"):
                    self.assertIn(label, text)
                report = check_page(page, 6.75, 8.5, require_type1=True)
                self.assertTrue(report["ok"], report)
                self.assertFalse(check_page(page, 3.25, 8.5)["ok"])

    def test_reject_expansion_that_narrows_group_interval(self):
        panel = {
            "margin_pp": .5,
            "benchmarks": {"Matrix": 1},
            "macro": {
                "estimate_pp": 1,
                "group_interval_pp": [.5, 1.5],
                "mc_expanded_interval_pp": [.6, 1.8],
            },
        }
        data = {"benchmarks": ["Matrix"], "score_rmse": panel, "near_order_error": panel}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contrast.pdf"
            with self.assertRaisesRegex(ValueError, "must contain"):
                primary_figure(data, path, width_in=6.75, min_pt=8.5)
            self.assertFalse(path.exists())

    def test_risk_type_size_and_exact_zero(self):
        labels = [f"Matrix {i}" for i in range(7)]
        def panel(first):
            return {"benchmarks": {
                label: {
                    "core_squared_error_pp2": first if i == 0 else 1 + i,
                    "unit_power_variance_pp2": 2 ** i,
                    "tuned_power_variance_pp2": (2 ** i) / 2,
                }
                for i, label in enumerate(labels)
            }}
        data = {"benchmarks": labels, "score": panel(0), "near_gap": panel(.1)}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "risk.pdf"
            scales = risk_figure(data, path, width_in=6.75, min_pt=8.5)
            self.assertEqual(scales, {"score": "linear", "near_gap": "log"})
            with pymupdf.open(path) as doc:
                page = doc[0]
                self.assertIn("Exact audit variance", page.get_text())
                report = check_page(page, 6.75, 8.5, require_type1=True)
                self.assertTrue(report["ok"], report)


if __name__ == "__main__":
    unittest.main()
