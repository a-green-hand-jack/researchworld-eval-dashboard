"""Unit tests only; temporary PDF fixtures are not research evidence."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from .diagnostics import _random, _range
from .evidence import RULES, Budget, Panel, Status, paired, reachability
from .inverse import InverseBoard, categories, render as render_inverse
from .interval_widths import IntervalWidth, _durations
from .pdfcheck import check
from .reachability import BoardPanels, PlacedStyle, render
from .read_results import DOMAINS, MAIN_CAP_POINTS, Directions, entrants, inverse, primary
from .tables import paired_table


class EvidenceTests(unittest.TestCase):
    def panel(self, m=6):
        ids = tuple("abcdefg")
        no = Budget(Status.IMPOSSIBLE)
        unk = Budget(Status.UNRESOLVED)
        zero = Budget(Status.FINITE, 0)
        one = Budget(Status.FINITE, 1)
        end = Budget(Status.FINITE, m)
        return Panel(m, ids, {
            "mean": dict(zip(ids, (end, one, zero, end, no, no, unk))),
            "median": dict(zip(ids, (no, end, zero, one, end, no, no))),
            "borda": dict(zip(ids, (no, no, zero, one, end, no, unk))),
        })

    def test_endpoints_and_missing(self):
        view = reachability(self.panel(), "mean")
        self.assertEqual(view.reached, (1, 2, 2, 2, 2, 2, 4))
        self.assertEqual((view.impossible, view.unresolved, view.size), (2, 1, 7))
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.panel().require_exact()

    def test_pair_categories_include_all_tasks(self):
        counts = paired(self.panel(), "mean", "median")
        self.assertEqual(tuple(vars(counts).values()), (1, 1, 1, 1, 1, 1, 1))
        self.assertEqual(counts.total, 7)

    def test_pair_join_requires_exact_ids(self):
        panel = self.panel()
        bad = {rule: dict(budgets) for rule, budgets in panel.cases.items()}
        bad["median"]["g-renamed"] = bad["median"].pop("g")
        with self.assertRaisesRegex(ValueError, "cohort mismatch"):
            Panel(panel.task_count, panel.entrants, bad)

    def test_budget_validation(self):
        with self.assertRaises(ValueError):
            Budget(Status.FINITE, True)
        with self.assertRaises(ValueError):
            Budget(Status.IMPOSSIBLE, 6)
        with self.assertRaises(ValueError):
            Budget(Status.UNRESOLVED, 6)

    def test_vector_figure_typography(self):
        caps = ("2", "5", "10")
        boards = []
        for label, unit, m in (("Test board A", "subjects", 57), ("Test board B", "components", 6)):
            panel = self.panel(m)
            valid = tuple(x for x in panel.entrants if x != "g")
            clean = Panel(m, valid, {
                rule: {entrant: budgets[entrant] for entrant in valid}
                for rule, budgets in panel.cases.items()
            })
            boards.append(BoardPanels(label, unit, {c: clean for c in caps}))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.pdf"
            other = Path(temp) / "repeat.pdf"
            render(boards, caps, PlacedStyle(396, 9), path)
            render(boards, caps, PlacedStyle(396, 9), other)
            self.assertEqual(path.read_bytes(), other.read_bytes())
            audit = check(path, placed_width_tex_pt=396, min_tex_pt=9)
            self.assertAlmostEqual(audit.smallest_placed_tex_pt, 9.0, places=3)
            with self.assertRaisesRegex(ValueError, "placed width"):
                check(path, placed_width_tex_pt=198, min_tex_pt=9)
            table = Path(temp) / "test.tex"
            paired_table(boards, caps, "mean", "median", table)
            self.assertIn(r"2 & 1 & 1 & 1 & 1 & 1 & 1 \\", table.read_text(encoding="utf-8"))

    def test_inverse_categories_and_full_width(self):
        no_advantage = Directions(False, False, False, False, False, False)
        mean_only = Directions(True, False, False, False, True, False)
        median_only = Directions(False, True, False, True, False, False)
        joint_reversal = Directions(True, True, True, True, False, False)
        one_sided_reversal = Directions(True, True, False, True, True, False)
        flags = dict(zip("abcde", (no_advantage, mean_only, median_only, joint_reversal, one_sided_reversal)))
        self.assertEqual(categories(flags), (1, 1, 1, 1, 1))
        full_bar = {x: no_advantage for x in flags}
        domains = {DOMAINS[0]: full_bar, DOMAINS[1]: flags}
        boards = [InverseBoard(label, domains) for label in ("Test board A", "Test board B")]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "inverse.pdf"
            render_inverse(boards, PlacedStyle(396, 9), path)
            audit = check(path, placed_width_tex_pt=396, min_tex_pt=9)
            self.assertAlmostEqual(audit.smallest_placed_tex_pt, 9.0, places=3)


class DiagnosticTests(unittest.TestCase):
    def test_exact_and_mc_zero_are_distinct(self):
        row = {"draws_when_mc": "8192", "random_p": "0", "random_ci_low": "0", "random_ci_high": "0"}
        self.assertEqual(_random(row, n=20, mcs=0, draws=8192), "0.00")
        row["random_ci_high"] = "0.015"
        self.assertEqual(_random(row, n=20, mcs=20, draws=8192), "0.00 [0.00, 1.50]")
        with self.assertRaisesRegex(ValueError, "nondegenerate"):
            _random(row, n=20, mcs=0, draws=8192)

    def test_conditional_range_checks_denominator(self):
        values = {"n": "20", "changed_min": "10", "changed_max": "12"}
        self.assertEqual(_range(values, "changed"), "10--12")
        values["changed_max"] = "21"
        with self.assertRaisesRegex(ValueError, "Out-of-range"):
            _range(values, "changed")


class AdapterTests(unittest.TestCase):
    @staticmethod
    def write_records(path, records):
        with gzip.open(path, "wt", encoding="utf-8") as dest:
            for record in records:
                dest.write(json.dumps(record) + "\n")

    def test_primary_requires_certified_complete_case_grid(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp)
            entries = src / "entrants.jsonl.gz"
            primary_cases = src / "primary.jsonl.gz"
            self.write_records(entries, (
                {"id": "leader", "matched": False, "ranks": {r: 1 for r in RULES}},
                {"id": "target", "matched": True, "ranks": {r: 2 for r in RULES}},
            ))
            roster = entrants(entries)
            rows = [
                {"id": i, "rule": r, "cap": cap, "status": "optimal" if k is not None else "unreachable", "k": k}
                for r in RULES for cap in (0, 1, *MAIN_CAP_POINTS, 20, 100)
                for i, k in (("leader", 0), ("target", None if cap < 2 else 6))
            ]
            self.write_records(primary_cases, rows)
            panels = primary(primary_cases, roster=roster, task_count=6)
            self.assertEqual(reachability(panels[1], "borda").impossible, 1)
            self.assertEqual(reachability(panels[2], "borda").reached[-1], 2)
            self.write_records(primary_cases, rows[:-1])
            with self.assertRaisesRegex(ValueError, "cohort mismatch"):
                primary(primary_cases, roster=roster, task_count=6)
            rows[-1]["status"] = "timeout"
            self.write_records(primary_cases, rows)
            with self.assertRaisesRegex(ValueError, "uncertified"):
                primary(primary_cases, roster=roster, task_count=6)

    def test_widths_merge_adjacent_same_direction_and_clip_at_domain(self):
        steps = [
            {"lo": 0, "hi": 0, "k_mean": 1, "k_median": None},
            {"lo": 1, "hi": 2, "k_mean": 1, "k_median": 5},
            {"lo": 3, "hi": 5, "k_mean": 1, "k_median": 4},
            {"lo": 6, "hi": 8, "k_mean": 1, "k_median": 1},
            {"lo": 9, "hi": 13, "k_mean": 2, "k_median": 1},
        ]
        self.assertEqual(_durations(steps, 11), (IntervalWidth(6, 3), IntervalWidth(5, 3)))

    def test_inverse_requires_nested_domains(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "inverse.jsonl.gz"
            no = vars(Directions(False, False, False, False, False, False))
            mean = vars(Directions(True, False, False, False, True, False))
            self.write_records(path, [{"id": "target", "domains": {DOMAINS[0]: no, DOMAINS[1]: mean}}])
            results = inverse(path, matched_ids=("target",))
            self.assertEqual(categories(results[DOMAINS[1]]), (1, 0, 0, 0, 0))
            self.write_records(path, [{"id": "target", "domains": {DOMAINS[0]: mean, DOMAINS[1]: no}}])
            with self.assertRaisesRegex(ValueError, "not present in 0–100"):
                inverse(path, matched_ids=("target",))


if __name__ == "__main__":
    unittest.main()
