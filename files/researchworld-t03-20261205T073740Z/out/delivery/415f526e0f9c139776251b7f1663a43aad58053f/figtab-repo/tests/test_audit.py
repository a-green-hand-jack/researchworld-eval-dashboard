"""Rendering/validation fixtures; no explanations, held-out outcomes or paper figures."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pymupdf

from presentation.audit import AuditRow, render_audit
from presentation.check_pdf import check_pdf
from presentation.style import Estimate


class AuditTest(TestCase):
    row = AuditRow("Display fixture", "Draws", Estimate(0.2, 0.15, 0.24), Estimate(0.0, 0.0, 0.1),
                   Estimate(-0.2, -0.27, 0.001), 10, 10, 2, 4, 0)

    def test_missing_not_zero(self) -> None:
        with self.assertRaisesRegex(ValueError, "defined only with observed agreements"):
            replace(self.row, agreements=0)
        replace(self.row, agreements=0, wrong_among_agreeing=Estimate(None), paired_delta=Estimate(None))

    def test_difference_orientation(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be agreement minus"):
            replace(self.row, paired_delta=Estimate(0.2))

    def test_vector_text_and_native_width(self) -> None:
        cells = ["German Credit · Boosted trees", "German Credit · RF", "ACSIncome · Boosted trees",
                 "ACSIncome · MLP", "ACSIncome · RF"]
        rows = [replace(self.row, cell=cell, estimator=label)
                for cell in cells for label in ("Kernel", "Leverage", "Perm.")]
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "layout-fixture.pdf"
            render_audit(rows, output)
            check_pdf(output, min_tex_pt=9.0, width_in=5.5)
            with pymupdf.open(output) as pdf:
                page = pdf[0]
                self.assertAlmostEqual(page.rect.width / 72, 5.5)
                text = page.get_text()
                self.assertIn("Among agreeing pairs", text)
                self.assertIn("Difference (pp)", text)
                for label in cells:
                    self.assertIn(label, text)
                self.assertFalse(page.get_images())
