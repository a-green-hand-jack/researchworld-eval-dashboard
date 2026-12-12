"""Checks for display rounding and grid visibility, not feasibility tests."""

from unittest import TestCase

from primary_exhibits import pp, reversal_stats, sci_pp


class PrimaryExhibitsTests(TestCase):
    def test_round_without_losing_positive_width(self):
        self.assertEqual(pp(None), "--")
        self.assertEqual(pp("0"), "0.00")
        self.assertEqual(pp("1/250"), r"$<0.01$")
        self.assertEqual(pp("21/200"), "0.11")

    def test_replay_error_remains_visible_at_small_scale(self):
        self.assertEqual(sci_pp(3.6842e-14), r"$3.68\times 10^{-14}$")
        self.assertEqual(sci_pp(9.999e-9), r"$1.00\times 10^{-8}$")
        self.assertEqual(sci_pp(0), "0")
        with self.assertRaises(ValueError):
            sci_pp(float("nan"))

    def test_reversal_is_not_imputed_from_grid_or_width(self):
        def cut(cap, a, b):
            return {"cap_exact": cap, "margin": {"mean": {"min_k": a}, "median": {"min_k": b}}}
        row = {
            "id": "fixture",
            "directions": {"mean": {"max_width_exact": "1/1000"}, "median": {"max_width_exact": "1/10"}},
            "cuts": [cut("1/50", None, None), cut("1/20", None, 5),
                     cut("1/10", None, None), cut("1/5", None, None)],
        }
        stats = reversal_stats([row], (1, 5))
        self.assertEqual(stats["n"], 1)
        self.assertEqual(stats["width_over_0_1pp"], {"both": 0, "one": 1, "neither": 0})
        self.assertEqual(stats["direction_seen_at_any_margin_cut"],
                         {"both": 0, "mean_only": 0, "median_only": 1, "neither": 0})
