"""Synthetic rendering-contract fixtures only. Never use these records as data."""

import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import unittest

from contract import (BOARDS, CAPS, COHORTS, DIRECTIONS, LIMITED_CAPS, MECHANISM, RULES,
                      Snapshot, board_decision)


def fixture(*, uncertified=True):
    doc = {"schema_version": 1, "snapshot": "synthetic-layout-fixture",
           "full_grid": [], "paired_grid": [], "unions": [], "mechanism": []}
    for b in BOARDS:
        n = 72 if b.key == "helm" else 4575
        for cohort, rule, cap, k in product(COHORTS, RULES, CAPS, range(b.d + 1)):
            base = int(cohort == "all-eligible")
            nc = n + 1 if base else n - 1
            reach = min(nc - base, (cap * k * (RULES.index(rule) + 1) * nc) // (120 * b.d))
            unknown = 1 if uncertified and rule == "borda" and cap == 1 and 0 < k < 3 else 0
            doc["full_grid"].append(dict(board=b.key, cohort=cohort, rule=rule, cap=cap, k=k, n=nc,
                                         already_first=base, reach=reach, fail=nc - base - reach - unknown,
                                         unresolved=unknown))
        totals = dict.fromkeys(DIRECTIONS, 0)
        for cap, k in product(LIMITED_CAPS, b.limited_k):
            a = 2 if cap == 10 else 0
            m = 1 if cap in (2, 20) else 0
            both = 5 if cap == 20 else 0
            unknown = 1 if uncertified and cap == 5 and k == 1 else 0
            totals["median_only"] += a
            totals["mean_only"] += m
            doc["paired_grid"].append(dict(board=b.key, cap=cap, k=k, n=n, median_only=a, mean_only=m,
                                           both=both, neither=n - a - m - both - unknown, unresolved=unknown))
        doc["unions"].append(dict(board=b.key, n=n, median_only=[2, 3] if uncertified else [2, 2],
                                  mean_only=[1, 2] if uncertified else [1, 1],
                                  both_directions=[0, 1] if uncertified else [0, 0]))
        for d, s in product(DIRECTIONS, MECHANISM):
            doc["mechanism"].append(dict(board=b.key, direction=d, state=s,
                                         cells=totals[d] if s == "gain" else 0,
                                         ids=(2 if d == "median_only" else 1) if s == "gain" else 0))
    return doc


class TestContract(unittest.TestCase):
    def setUp(self):
        self.data = fixture()

    def test_complete(self):
        snap = Snapshot.load(self.data)
        self.assertEqual(len(snap.full), 3120)
        self.assertEqual(len(snap.paired), 35)
        self.assertEqual(snap.full["helm", "all-eligible", "borda", 1, 1]["unresolved"], 1)
        self.assertEqual(snap.full["helm", "all-eligible", "mean", 0, 0]["already_first"], 1)
        self.assertEqual(snap.paired["oll", 10, 3]["median_only"], 2)

    def test_missing_and_duplicate(self):
        for duplicate in (True, False):
            d = deepcopy(self.data)
            if duplicate:
                d["paired_grid"].append(d["paired_grid"][0])
            else:
                d["paired_grid"].pop()
            with self.assertRaises(ValueError):
                Snapshot.load(d)

    def test_status_checked(self):
        self.data["paired_grid"][0]["neither"] -= 1
        with self.assertRaisesRegex(ValueError, "counts sum to"):
            Snapshot.load(self.data)

    def test_zero_budget(self):
        self.data["full_grid"][0]["reach"] += 1
        self.data["full_grid"][0]["fail"] -= 1
        with self.assertRaisesRegex(ValueError, "no change"):
            Snapshot.load(self.data)

    def test_monotonic_certification(self):
        row = next(r for r in self.data["full_grid"] if r["cap"] == 1 and r["k"] == 1)
        row["fail"], row["unresolved"], row["reach"] = 0, 0, row["n"]
        with self.assertRaisesRegex(ValueError, "monotonicity"):
            Snapshot.load(self.data)

    def test_mechanism_reconciles_with_confirmed_discordance(self):
        self.data["mechanism"][0]["cells"] += 1
        with self.assertRaisesRegex(ValueError, "crossed-gap support"):
            Snapshot.load(self.data)

    def test_stack_bracket_is_text_not_line_spacing(self):
        from render import stack

        self.assertEqual(stack("Median", "[IQR]"), r"\shortstack{{Median} \\ {[IQR]}}")

    def test_threshold_boundary(self):
        def verdict(a, b):
            return board_decision(dict(n=41, median_only=a, mean_only=b))
        self.assertEqual(verdict([1, 2], [1, 2]), ("No", 3))
        self.assertEqual(verdict([3, 3], [2, 3]), ("Unresolved", 3))
        self.assertEqual(verdict([3, 3], [3, 3]), ("Yes", 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--certified", action="store_true")
    args = parser.parse_args()
    args.output.write_text(json.dumps(fixture(uncertified=not args.certified)), encoding="utf-8")
