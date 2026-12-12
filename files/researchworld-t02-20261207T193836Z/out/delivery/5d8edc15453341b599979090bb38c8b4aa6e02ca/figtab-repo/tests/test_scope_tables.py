"""That the matched coverage contrast cannot accidentally use the full primary cohort."""
from decimal import Decimal
from types import SimpleNamespace
import unittest

from tools.scope_tables import main_coverage


def fixture_effect(value):
    return dict(n=2, n_known=2, mean=value, e_ci=[-.085, .14], one_sided_alpha=.025)


class ScopeTables(unittest.TestCase):
    def test_same_subset_with_secondary_intervals(self):
        input_row = dict(key="native.wait", n_assigned=5, estimate=Decimal("-.12"))
        incoming = {"snapshot": "fixture", "rows": [input_row]}
        common = dict(block_ids=[1, 3],
                      primary_common={"native_L": fixture_effect(.02), "fork_G": fixture_effect(.09)},
                      higher_common={"native_L": fixture_effect(-.01), "fork_G": fixture_effect(.03)})
        summary = dict(coverage_common_support=common,
                       coverage_minus_primary={"native_L": fixture_effect(-.03), "fork_G": fixture_effect(-.06)})
        snap = SimpleNamespace(summary=summary, coverage=SimpleNamespace(by_id={1: {}, 3: {}}))
        result = {r["key"]: r for r in main_coverage(incoming, snap)["rows"]}
        self.assertEqual(result["native.wait"], input_row)
        self.assertEqual(result["coverage.native_primary"]["estimate"], Decimal(".02"))
        self.assertEqual(result["coverage.native_high"]["estimate"], Decimal("-.01"))
        self.assertEqual(result["coverage.native_difference"]["estimate"], Decimal("-.03"))
        for key, r in result.items():
            if key.startswith("coverage."):
                self.assertEqual((r["n_assigned"], r["interval"]["scope"], r["interval"]["level"], r["lower"]),
                                 (2, "pointwise", Decimal(".95"), Decimal("-.085")))
        snap.coverage.by_id[4] = {}
        with self.assertRaisesRegex(ValueError, "complete higher-coverage roster"):
            main_coverage(incoming, snap)


if __name__ == "__main__":
    unittest.main()
