"""Tiny count-schema tests, not empirical input or a proof of the manuscript."""

from dataclasses import replace
from unittest import TestCase

from paired_display import CATEGORIES, CutCounts, PanelCounts, validate_panel


def panel_fixture():
    categories = {key: int(key == "unknown") for key, _ in CATEGORIES}
    return PanelCounts(
        "Test fixture", (1,), (2,), {(1, 2): CutCounts(0, 0, 0, 0, 1)},
        2, 1, 1, categories, categories.copy(),
    )


class PairedDisplayTests(TestCase):
    def test_unknown_is_in_denominator(self):
        panel = panel_fixture()
        validate_panel(panel)
        with self.assertRaisesRegex(ValueError, "do not sum"):
            validate_panel(replace(panel, cuts={(1, 2): CutCounts(0, 0, 0, 0, 0)}))

    def test_missing_cut(self):
        with self.assertRaisesRegex(ValueError, "wrong joint count grid"):
            validate_panel(replace(panel_fixture(), k_cuts=(1, 2)))

    def test_incoherent_cohort(self):
        panel = panel_fixture()
        other = {key: int(key == "equal") for key, _ in CATEGORIES}
        with self.assertRaisesRegex(ValueError, "near-top frontier count exceeds full"):
            validate_panel(replace(panel, frontier_near_top=other))

    def test_negative_counts(self):
        panel = panel_fixture()
        with self.assertRaisesRegex(ValueError, "do not sum"):
            validate_panel(replace(panel, cuts={(1, 2): CutCounts(-1, 2, 0, 0, 0)}))
