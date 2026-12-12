"""Check budget plotting and unsupported-endpoint handling on unit-test fixtures."""

from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from presentation.audit_pdf import main
from presentation.budget import BudgetPoint, ModelRetentionGate, render_budget
from presentation.style import CONTENT_FLOOR_TEX_PT, TEXTWIDTH_BP


BASE = BudgetPoint(0, 6.0, 6.0, 6.5, 60, 10, 5, 6)
UNBOUNDED = BudgetPoint(1, 3.0, 4.0, None, 30, 10, 5, 5)
UNSCORED = BudgetPoint(2, None, None, None, 0, 0, 0, 0)


class BudgetTest(unittest.TestCase):
    def test_render_includes_availability_notes_and_retention(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "unit-test-only.pdf"
            render_budget([BASE, UNBOUNDED, UNSCORED], path,
                          model_gate=ModelRetentionGate([0.99, 0.98, 0], 0.95))
            args = [str(path), "--min-tex-pt", str(CONTENT_FLOOR_TEX_PT),
                    "--place-width-tex-pt", str(TEXTWIDTH_BP * 72.27 / 72)]
            for fragment in ("Band unavailable", "MAE undefined", "Remaining scoring support",
                             "No probes, matched targets", "Recorded targets", "Attempted tasks (k)",
                             "Scored eligible models", "Model threshold (95%)"):
                args.extend(["--expect", fragment])
            with redirect_stdout(StringIO()) as out:
                rc = main(args)
            self.assertEqual(rc, 0, out.getvalue())

    def test_rejects_error_for_empty_residual(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "MAE without recorded targets"):
                render_budget([BASE, replace(UNSCORED, mae=0, matched_no_query_mae=0)],
                              Path(directory) / "should-not-exist.pdf")

    def test_rejects_misaligned_model_gate(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "valid fraction per budget"):
                render_budget([BASE, UNBOUNDED], Path(directory) / "should-not-exist.pdf",
                              model_gate=ModelRetentionGate([0.99], 0.95))

    def test_rejects_missing_matched_reference(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "must be paired"):
                render_budget([BASE, replace(UNBOUNDED, matched_no_query_mae=None)],
                              Path(directory) / "should-not-exist.pdf")
