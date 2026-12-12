"""Temporary layout-only fixtures (not score results)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_figure_type import audit
from style import MINIMUM_TEX_PT, TEXT_WIDTH_BP
from views import BudgetPoint, Effect, draw_budget, draw_effects


class DisplayLayoutTest(unittest.TestCase):
    def setUp(self):
        tempdir = TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        self.out = Path(tempdir.name) / "test.pdf"

    def check_text(self, *labels):
        _, violations = audit(self.out, 1, MINIMUM_TEX_PT, TEXT_WIDTH_BP, None, list(labels))
        self.assertEqual(violations, [])

    def test_effect_labels_and_unavailable_interval(self):
        draw_effects([
            Effect("Row-held-out gain", 1.1, -2.0, 3.6),
            Effect("Publisher-blocked gain", .4, .1, .8),
            Effect("Change in gain", .7, None, None),
        ], self.out, xlabel="MAE difference (points)", practical_margin=1)
        self.check_text("MAE difference (points)", "Publisher-blocked gain", "1.10 [−2.00, 3.60]", "0.70 (no interval)")

    def test_budget_labels_and_gap(self):
        draw_budget([
            BudgetPoint(0, 8., 9., 8.), BudgetPoint(1, None, None, None), BudgetPoint(2, 4., 6., 7.),
        ], self.out, tolerances=(2., 5.))
        self.check_text("Attempted tasks, k", "Group-macro MAE (points)", "No query, same targets", "Simultaneous upper bound")

    def test_budget_without_inferential_bound(self):
        draw_budget([BudgetPoint(0, 8., None, None)], self.out, tolerances=(2., 5.))
        self.check_text("Panel MAE")
        _, violations = audit(self.out, 1, MINIMUM_TEX_PT, None, None, ["Simultaneous upper bound"])
        self.assertEqual(violations, ["Missing expected label: 'Simultaneous upper bound'"])

    def test_invalid_rows_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid interval"):
            Effect("Change in gain", .7, .5, .4)
        with self.assertRaisesRegex(ValueError, "unscorable budget"):
            BudgetPoint(2, None, 7., None)
        with self.assertRaisesRegex(ValueError, "must agree"):
            BudgetPoint(0, 6., None, 7.)


if __name__ == "__main__":
    unittest.main()
