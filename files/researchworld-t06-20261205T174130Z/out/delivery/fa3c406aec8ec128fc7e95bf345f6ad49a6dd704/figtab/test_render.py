"""Check the analysis/display contract without shipping mock empirical outputs."""

import unittest

from audit_display import State
from noise_exports import estimate
from render import Run, bracket, core_key, one_index


class ExportTests(unittest.TestCase):
    def test_unreachable_is_serialized_with_two_nulls_but_is_defined(self):
        r = {"L": None, "U": None, "resolution": "unreachable"}
        b = bracket(r)
        self.assertTrue(b.defined)
        self.assertIs(b.state(0), State.CERTIFIED)
        r["resolution"] = "baseline_unresolved"
        self.assertIs(bracket(r).state(0), State.UNDEFINED)
        r["resolution"] = "open"
        with self.assertRaises(ValueError):
            bracket(r)

    def test_duplicate_key_and_distinct_ridge_variant(self):
        with self.assertRaises(ValueError):
            one_index([{"rep": 0}, {"rep": 0}], lambda x: x["rep"])
        self.assertEqual(core_key("matched_human", "shared", "ridge_1"),
                         ("panel", 0, "ridge_1", 1., "matched_human", "shared"))

    def test_leader_reduction_read_back_requires_all_challengers(self):
        p = {
            "entrants": 3, "regime": "arena", "leader": "a", "scores": {"a": 2, "b": 1, "c": 0},
            "numerically_sorted": ["a", "b", "c"], "case_count": 3, "fit_rows": 10, "editable_rows": 9,
        }
        ab = dict(upper_model="a", lower_model="b", L=3, U=5, resolution="interval",
                  roles=["leader", "adjacent"], fit_rows=10, editable_rows=9)
        ac = dict(ab, lower_model="c", L=2, U=6, roles=["leader"])
        bc = dict(ab, upper_model="b", lower_model="c", roles=["adjacent"])
        leader = dict(leader="a", case_count=2, L=2, U=5, resolution="interval", fit_rows=10, editable_rows=9)
        cases = {("a", "b"): ab, ("a", "c"): ac, ("b", "c"): bc}
        self.assertEqual(len(Run(p, leader, cases).adjacent()), 2)
        with self.assertRaises(ValueError):
            Run(p, dict(leader, L=3), cases)
        with self.assertRaises(ValueError):
            Run(p, leader, {k: v for k, v in cases.items() if k != ("a", "c")})

    def test_noise_reducer_fields_keep_exact_ties_and_failures_distinct(self):
        record = dict(draws=5, baseline_unresolved=0, strict_crossings=1, ambiguous_trials=2,
                      boundary=1, fit_failed=1, strict_retention=1, exact_retained_ties=1, trials_resolved=3,
                      crossing_fraction_lower=.2, crossing_fraction_upper=.6, mc_lower95=.01, mc_upper95=.98)
        d = estimate(record)
        self.assertEqual((d.w, d.retained_ties, d.ambiguous, d.failed, d.trials), (1, 1, 2, 1, 5))
        self.assertEqual((d.outer_lower, d.outer_upper), (.01, .98))
        with self.assertRaises(ValueError):
            estimate(dict(record, crossing_fraction_lower=1/3))
        with self.assertRaises(ValueError):
            estimate(dict(record, exact_retained_ties=0))

    def test_zero_budget_and_unresolved_baseline_do_not_require_an_interval(self):
        self.assertIsNone(estimate(dict(draws=0)))
        self.assertIsNone(estimate(dict(draws=10, baseline_unresolved=10)))


if __name__ == "__main__":
    unittest.main()
