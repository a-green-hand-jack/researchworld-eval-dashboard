"""Regression checks for alternate-rule columns and scenario metadata."""

from types import SimpleNamespace
import unittest

from evidence_tables import scope


class _Packet:
    def __init__(self, *, upper_count=1, units="display points"):
        self.upper_count = upper_count
        self.units = units

    def json(self, _):
        return {"designs": {"upper_median": {
            "settings": {"caps": self.units}, "task_indices": list(range(6)),
            "target_indices": [0, 1],
            "group": {"5": {"n_targets": 2, "reach_count": {
                "mean": [0] * 7, "median": [2] * 7, "upper_median": [self.upper_count] * 7,
                "borda": [0] * 7,
            }}},
        }}}

    def jsonl(self, _):
        fail = {"status": "impossible", "k": None}
        win = {"status": "optimal", "k": 1}
        for i in range(2):
            yield {"board": "open", "scenario": "upper_median", "target": i, "cap": 5,
                   "rules": {"mean": fail, "median": win, "upper_median": win if i == 0 else fail,
                             "borda": fail}}


class TestEvidenceTables(unittest.TestCase):
    board = SimpleNamespace(key="open", label="Test board", m=6, doc={"matched": [0, 1]})

    def test_alternate_rank_statistic_uses_its_own_case_column(self):
        fragment = scope(_Packet(), [self.board], full=True)
        self.assertIn("Median or control", fragment)
        self.assertIn("Fourth score in place of median & 5 pt & 0 & 1 & 0", fragment)

    def test_catches_mislabeled_unit_or_broken_summary(self):
        with self.assertRaisesRegex(ValueError, "unexpected cap units"):
            scope(_Packet(units="raw points"), [self.board], full=True)
        with self.assertRaisesRegex(ValueError, "summary/case mismatch"):
            scope(_Packet(upper_count=2), [self.board], full=True)


if __name__ == "__main__":
    unittest.main()
