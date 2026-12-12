"""Render smoke tests use arbitrary test values in a temporary directory only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf

from layout import min_pdf_text_size
from mechanism import Decomposition, render as render_mechanism
from public import AuditCell, COMPARATORS, Estimate, STYLES, render as render_public


class VectorLayoutTest(unittest.TestCase):
    def test_public_text_survives_full_width_placement(self):
        cells = [AuditCell(name, 200, n, 1_000, 1,
                           dict.fromkeys(STYLES, Estimate(.98, .97, .99)),
                           dict(zip(COMPARATORS, (Estimate(-.03, -.04, -.02),
                                                  Estimate(.02, .01, .04),
                                                  Estimate(.1, .08, .12)))))
                 for name in ("First mock cohort", "Second mock cohort") for n in (16, 32)]
        with TemporaryDirectory() as temp:
            file = Path(temp) / "public.pdf"
            self.assertGreaterEqual(render_public(cells, file, width_in=5.5, min_type_pt=9), 9)
            with pymupdf.open(file) as doc:
                self.assertIn("Second mock cohort (M = 200)", doc[0].get_text())
            with self.assertRaisesRegex(ValueError, "minimum"):
                min_pdf_text_size(file, placement_in=4.5, min_type_pt=9)

    def test_mechanism_legend_distinguishes_exact_and_mc(self):
        cells = [Decomposition("Exact mock case", 20, 0, 0, .03, .03, None),
                 Decomposition("Repeated mock case", 40, .05, .01, -.03, -.02,
                               Estimate(-.02, -.025, -.015))]
        with TemporaryDirectory() as temp:
            file = Path(temp) / "mechanism.pdf"
            self.assertGreaterEqual(render_mechanism(cells, file, width_in=5.5, min_type_pt=9), 9)
            with pymupdf.open(file) as doc:
                text = doc[0].get_text()
                self.assertIn("Total (exact)", text)
                self.assertIn("Total (audits)", text)

    def test_inconsistent_decomposition_is_not_drawn(self):
        with self.assertRaisesRegex(ValueError, "sum to total"):
            Decomposition("Incompatible mock case", 20, .1, .02, -.05, -.06, None)


if __name__ == "__main__":
    unittest.main()
