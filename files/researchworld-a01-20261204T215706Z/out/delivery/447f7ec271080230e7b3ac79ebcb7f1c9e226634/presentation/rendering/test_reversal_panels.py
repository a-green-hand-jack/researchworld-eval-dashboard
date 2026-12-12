"""Exercise a same-cohort display with local artificial records, not results."""

import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

from orderings import Directions
from reversal_panels import ComparisonDomains, plot_reversal_counts, reversal_handles
from vector import ICML_FULL_WIDTH, TARGET_MIN_FONT_BP, icml_style, save_vector


class TestReversalFigure(unittest.TestCase):
    def test_narrow_domain_flags_must_hold_in_full_domain(self):
        narrower = Directions("a", True, False, False, False)
        wider = Directions("a", False, False, True, False)
        comparison = ComparisonDomains("Board", ["a"], [narrower], [wider])
        with self.assertRaisesRegex(ValueError, "direction lost"):
            comparison.summaries()

    def test_fixed_width_searchable_figure(self):
        n = 2
        board = ComparisonDomains("Test board", ["a", "b"], [
            Directions("a", True, False, False, False),
            Directions("b", False, False, True, False),
        ], [
            Directions("a", True, True, False, False),
            Directions("b", False, True, True, False),
        ])
        self.assertEqual(len(board.entrant_ids), n)
        with tempfile.TemporaryDirectory() as tmp, plt.rc_context(icml_style(TARGET_MIN_FONT_BP)):
            path = Path(tmp) / "test.pdf"
            fig, axes = plt.subplots(ncols=2, figsize=(ICML_FULL_WIDTH, 2), layout="constrained")
            try:
                for ax in axes:
                    unresolved = plot_reversal_counts(ax, board, min_font_bp=TARGET_MIN_FONT_BP)
                    self.assertFalse(unresolved)
                fig.legend(handles=reversal_handles(), loc="outside lower center", ncol=2,
                           frameon=False)
                save_vector(fig, path, "Test figure")
                with pymupdf.open(path) as pdf:
                    text = pdf[0].get_text()
                    self.assertIn("2/2 reversals (1 finite, 1 one-sided)", text)
                    self.assertIn("0/2 reversals (0 finite, 0 one-sided)", text)
                    self.assertTrue(all(f[2] == "Type1" for f in pdf[0].get_fonts()))
            finally:
                plt.close(fig)


if __name__ == "__main__":
    unittest.main()
