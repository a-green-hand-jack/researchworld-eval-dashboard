"""Unit tests of layout adapters, not empirical estimates."""
import unittest

from presentation import assets, controls


class AssetTests(unittest.TestCase):
    def test_primary_preserves_sign_and_empty_pair_support(self):
        records = []
        for endpoint in ("rmse", "near_order_error"):
            for bm in (*assets.OPEN, "MACRO"):
                defined = endpoint == "rmse" or bm != "bbh"
                records.append(dict(endpoint=endpoint, benchmark=bm, n_rows="8", n_pairs="5" if defined else "0",
                                    estimate_pp="-1.2" if defined else "", lo_pp="-2", hi_pp="0",
                                    margin_pp="0.5" if endpoint == "rmse" else "2",
                                    expanded_lo_pp="-2.1", expanded_hi_pp="0.1"))
        view = assets.primary_view(records)
        self.assertEqual(view["score_rmse"]["benchmarks"]["BBH"], -1.2)
        self.assertIsNone(view["near_order_error"]["benchmarks"]["BBH"])
        self.assertEqual(view["near_order_error"]["macro"]["mc_expanded_interval_pp"], [-2.1, .1])

    def test_risk_uses_unit_and_tuned_records_without_averaging(self):
        records = []
        for endpoint in ("score", "near_gap"):
            for bm in assets.OPEN:
                for method, value in (("audit_lambda1", "3.2"), ("audit_joint", "4.1")):
                    records.append(dict(endpoint=endpoint, benchmark=bm, regime="publisher", budget="32",
                                        method=method, n_cases="2", core_bias2_pp2=".5", exact_audit_var_pp2=value))
        got = assets.risk_view(records)["near_gap"]["benchmarks"]["BBH"]
        self.assertEqual(got, {"core_squared_error_pp2": .5, "unit_power_variance_pp2": 3.2,
                               "tuned_power_variance_pp2": 4.1})
        records[-1]["n_cases"] = "3"
        with self.assertRaisesRegex(ValueError, "unequal matched comparison support"):
            assets.risk_view(records)

    def test_main_table_distinguishes_regimes_and_undefined_cells(self):
        keyed = {}
        for regime in assets.REGIMES:
            for method in assets.METHODS:
                keyed[(regime, "MACRO", "32", method)] = {
                    **dict(zip(assets.MEASURES, ["1.5", "1", "", ".3", ".2"])),
                    "n_rows": 8, "n_pairs": 0, "n_benchmarks": 2, "n_defined_near_benchmarks": 0,
                }
        got = assets.main_comparison(keyed)
        self.assertIn(r"\begin{tabular}{@{}lrrrrrrrrr@{}}", got)
        self.assertIn("Model-name holdout", got)
        self.assertIn("1.50 & 1.00 & \\textemdash{} & 0.300 & 0.200", got)
        self.assertIn("gp-IRT on anchors", got)
        self.assertNotIn("resizebox", got)
        self.assertNotIn("tab:sparse-detail", got)

    def test_allocation_slot_ranges_and_eligible_support(self):
        allocation = [dict(regime="publisher", budget=32, resolution="fine", benchmark=bm, fold=0,
                           moved_joint_score=1 if bm == "bbh" else 0, free_slots=2) for bm in assets.OPEN]
        self.assertEqual(controls._slots(allocation, "fine_joint_vs_score"), ("0--1", "2"))
        effect = dict(regime="publisher", budget=32, resolution="fine", method_a="audit_joint",
                      method_b="audit_score", population="all", delta_gap_var_pp2="0", lo_gap_var_pp2="0",
                      hi_gap_var_pp2="0", n_changed_panels=1, n_panels=7, n_changed_pairs=0, n_pairs=6)
        effects = [dict(effect, benchmark=bm) for bm in (*assets.OPEN, "MACRO")]
        obs = dict(estimate_pp=0, lo_pp=-.1, hi_pp=.1, mc_half_pp=.05, n_pairs=6)
        text = controls.exact_gap_panel(effects, obs, obs)
        self.assertIn("0/6 eligible pairs", text)
        self.assertIn("No implemented allocation contrast on eligible pairs", text)

    def test_escape_and_committed_font_sizes(self):
        self.assertEqual(assets.tex("A_1 & B#2 {}"), r"A\_1 \& B\#2 \{\}")
        self.assertEqual(assets.fmt(-.0001, 2, signed=True), "0.00")
        self.assertEqual(assets.fmt(1.01, 2, signed=True), "$+1.01$")


if __name__ == "__main__":
    unittest.main()
