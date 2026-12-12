"""Check rendering and semantics on geometry-only trial count fixtures."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

from check_sizes import inspect_asset
from stochastic import (Audit, BudgetPoint, NativePanel, TrialSummary,
                        make_native_random, native_random_counts_tex, render_native_random)


def panels_fixture():
    return (
        NativePanel("Arena / crowd", 100_000, (
            BudgetPoint(0, Audit.CERTIFIED, None),
            BudgetPoint(100, Audit.CERTIFIED, TrialSummary(2000, 0, 0, 0., .00184)),
            BudgetPoint(250, Audit.UNRESOLVED, TrialSummary(2000, 0, 0, 0., .00184)),
            BudgetPoint(500, Audit.UNRESOLVED, TrialSummary(2000, 0, 4, 0., .004)),
            BudgetPoint(1000, Audit.WITNESS, TrialSummary(2000, 5, 3, .001, .008)),
            BudgetPoint(2000, Audit.WITNESS, TrialSummary(2000, 20, 1, .004, .017)),
            BudgetPoint(5000, Audit.WITNESS, None),
        )),
        NativePanel("MT-Bench / humans", 2000, (
            BudgetPoint(0, Audit.CERTIFIED, None),
            BudgetPoint(2, Audit.UNRESOLVED, TrialSummary(2000, 10, 0, .002, .009)),
        )),
        NativePanel("MT-Bench / GPT-4", 1000, (), "No strict winner"),
    )


class StochasticTest(unittest.TestCase):
    def test_ambiguity_is_counted_not_dropped(self):
        t = TrialSummary(2000, 3, 7, .001, .008)
        self.assertEqual(t.empirical, (3 / 2000, 10 / 2000))
        for counts in ((0, 0, 0), (2000, 1999, 2), (2000, 0, -1), (2000, .5, 0)):
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                TrialSummary(*counts, 0., 1.)
        with self.assertRaises(ValueError):
            TrialSummary(100, 1, 2, 0., .029)
        with self.assertRaises(ValueError):
            BudgetPoint(4, Audit.CERTIFIED, t)

    def test_vector_export_and_boxes_at_width(self):
        panels = panels_fixture()
        with TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "native_random.pdf"
            render_native_random(panels, pdf)
            a = inspect_asset(pdf)
            self.assertAlmostEqual(a.width_bp, 396.)
            self.assertGreaterEqual(a.min_size_bp, 8.99)
            with pymupdf.open(pdf) as doc:
                p = doc[0]
                text = p.get_text()
                self.assertIn("Structural zero", text)
                self.assertIn("Not run", text)
                self.assertIn("No strict winner", text)
                self.assertTrue(all(font[2] != "Type3" for font in p.get_fonts()))
        fig = make_native_random(panels, zoom_mt=True)
        try:
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            self.assertNotEqual(fig.axes[0].get_ylim(), fig.axes[2].get_ylim())
            self.assertEqual(fig.axes[2].get_ylim(), fig.axes[4].get_ylim())
            boxes = [ax.get_tightbbox(renderer) for ax in fig.axes]
            footer = [a.get_window_extent(renderer) for a in [*fig.legends, fig._supxlabel]]
            for b in boxes + footer:
                self.assertTrue(fig.bbox.contains(b.x0, b.y0), b)
                self.assertTrue(fig.bbox.contains(b.x1, b.y1), b)
            for i, first in enumerate(footer):
                for second in footer[i+1:]:
                    self.assertFalse(first.overlaps(second), (first, second))
        finally:
            plt.close(fig)

    def test_count_table_distinguishes_missing_cases(self):
        table = native_random_counts_tex(panels_fixture())
        self.assertIn("500 & 0.5 & 2000 & 0 & 4 & [0, 0.2] & [0, 0.4] & Unresolved", table)
        self.assertIn("5000 & 5 & -- & -- & -- & -- & -- & Witnessed", table)
        self.assertIn("No strict winner", table)


if __name__ == "__main__":
    unittest.main()
