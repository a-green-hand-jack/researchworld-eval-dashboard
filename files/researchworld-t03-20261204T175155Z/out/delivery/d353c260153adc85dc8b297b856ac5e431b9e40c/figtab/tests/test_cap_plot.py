"""Layout and input-contract tests, using arbitrary unit-test coordinates."""

import math
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from cap_plot import Rate, draw_vs_cap, save_vs_cap
from check_pdf_type import inspect_type
from style import WIDTH_BP


class CapPlotTest(unittest.TestCase):
    def setUp(self):
        self.datasets = ("Dataset A", "Dataset B", "Dataset C")
        self.models = ("Random forest", "MLP")
        self.methods = ("First estimator", "Second estimator", "Third estimator")
        self.data = {
            (ds, model, method): {
                1000: Rate(.3, .2, .4),
                2000: Rate(.4, .3, .5),
                4000: Rate(.6, .5, .7),
                8000: Rate(.7, .6, .8),
            }
            for ds in self.datasets for model in self.models for method in self.methods
        }
        self.args = (self.data, self.datasets, self.models, self.methods)
        self.labels = {"ylabel": "Test endpoint (%)", "xlabel": "Test work cap", "criterion": .95}

    def test_full_width_pdf_and_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "exhibit-fixture.pdf"
            save_vs_cap(path, *self.args, title="Test fixture only", **self.labels)
            sizes = inspect_type(path, 1, 8, placed_width_bp=WIDTH_BP)
            self.assertEqual(sum("Test endpoint (%)" in text for _, text in sizes), 1)
            self.assertEqual(sum("8,000" in text for _, text in sizes), 6)
            self.assertEqual(sum("First estimator" in text for _, text in sizes), 1)
        fig = draw_vs_cap(*self.args, **self.labels)
        try:
            fig.canvas.draw()
            for ax in fig.axes:
                bounds = [label.get_window_extent() for label in ax.get_xticklabels()]
                for left, right in zip(bounds, bounds[1:]):
                    self.assertLess(left.xmax, right.xmin, "neighboring cap labels overlap")
        finally:
            plt.close(fig)

    def test_missing_or_unmatched_grid(self):
        key = next(iter(self.data))
        self.data[key].pop(2000)
        with self.assertRaisesRegex(ValueError, "nonmatching work cap grids"):
            draw_vs_cap(*self.args, **self.labels)
        self.data[key][2000] = None
        fig = draw_vs_cap(*self.args, **self.labels)
        try:
            self.assertTrue(math.isnan(fig.axes[0].lines[1].get_ydata()[1]))
        finally:
            plt.close(fig)
