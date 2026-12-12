"""Budget-anchor table checks on count fixtures."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from budget_table import AnchorPanel, anchor_keys, validate_panel, write_budget_anchors
from paired_display import CutCounts


def anchor_fixture():
    known = CutCounts(0, 0, 0, 1, 0)
    unresolved = CutCounts(0, 0, 0, 0, 1)
    groups = {cut: (unresolved, known) for cut in anchor_keys(5)}
    return AnchorPanel("Test fixture", 2, 5, 1, 1, groups, groups.copy())


class BudgetTableTests(TestCase):
    def test_ceilings_and_cap_units(self):
        self.assertEqual(anchor_keys(7), ((1, 20), (2, 5), (4, 10)))
        self.assertEqual(anchor_keys(6), ((1, 20), (2, 5), (3, 10)))

    def test_missing_cut(self):
        panel = anchor_fixture()
        with self.assertRaisesRegex(ValueError, "missing/unexpected"):
            validate_panel(replace(panel, full={}))

    def test_unknown_not_rendered_as_neither(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "anchors.tex"
            write_budget_anchors((anchor_fixture(),), output)
            # Margin: unknown. Sole first: neither. Preserve these counts in distinct columns.
            self.assertIn("1 & 20 & 0 & 0 & 0 & 0 & 1 & 0 & 0 & 0 & 1 & 0", output.read_text())
            self.assertNotIn(r"\resizebox", output.read_text())
