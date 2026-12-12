"""Display-geometry and missing-severity fixtures, not study results."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pymupdf

from presentation.boundary import GapRow, render_boundary
from presentation.check_pdf import check_pdf
from presentation.style import Estimate


class BoundaryTest(TestCase):
    row = GapRow("Model fixture", "≤1%", 7, 40, 8, Estimate(0.2, 0.0, 0.4), Estimate(0.06, 0.02, 0.22), 3)

    def test_no_observed_wrong_outputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires wrong displays"):
            replace(self.row, wrong=0, mismatch=Estimate(0.0))
        replace(self.row, wrong=0, mismatch=Estimate(0.0), wrong_regret=Estimate(None), wrong_cases=0)

    def test_one_case_cannot_show_a_bar_even_with_repeated_wrong_fits(self) -> None:
        with self.assertRaisesRegex(ValueError, 'one-case regret must not carry an interval'):
            replace(self.row, wrong_cases=1)
        point = replace(self.row, wrong_cases=1, wrong_regret=Estimate(self.row.wrong_regret.value))
        self.assertEqual(point.wrong_regret, Estimate(.06))

    def test_full_size_labels_and_empty_stratum(self) -> None:
        rows = [self.row, replace(self.row, stratum="1–5%"),
                GapRow(self.row.cell, ">5%", 0, 0, 0, Estimate(None), Estimate(None), 0)]
        rows += [replace(row, cell="A second model") for row in rows]
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "boundary-fixture.pdf"
            render_boundary(rows, output)
            check_pdf(output, min_tex_pt=9.0, width_in=5.5)
            with pymupdf.open(output) as pdf:
                text = pdf[0].get_text()
                for key in ("Normalized regret (%)", "Wrong among valid (%)", "8 / 40", "0 / 0", "NA", "≤1%"):
                    self.assertIn(key, text)
