"""Synthetic unit tests only; no benchmark outputs or deliverable assets."""

import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from evidence import Board, Case, Primary, RULES
from read_audit import INF, Q, validate_ranks
from render_primary import draw_reach, escape_tex, pair_tabular
from render_followups import mc_se_cell
from render_reversals import exact_intervals
from reversal import Reversal, summarize
from verify_artwork import check_artwork


def fixture(board, caps=(2, 5, 10)):
    # Seven entrants deliberately cover every outcome for mean vs median.
    budgets = [(1, 2), (2, 2), (2, 1), (1, None), (None, 1), (None, None), ("?", 1)]
    for cap in caps:
        for entrant, (a, b) in zip(board.matched, budgets, strict=True):
            for rule, k in zip(RULES, (a, b, board.tasks), strict=True):
                status = "unreachable" if k is None else "unresolved" if k == "?" else "optimal"
                yield Case(board.key, entrant, cap, rule, status, k if status == "optimal" else None)


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.b = Board("test", "Test Board", 3, "tests", tuple("abcdefg"))
        self.rows = list(fixture(self.b))
        self.caps = (2, 5, 10)
        self.p = Primary([self.b], self.caps, self.rows)

    def test_pair_partition_and_denominator(self):
        counts = self.p.pair(self.b, 5, "mean", "median")
        self.assertEqual(list(counts.values()), [1] * 7)
        self.assertEqual(sum(counts.values()), len(self.b.matched))
        self.assertIn("Unresolved", pair_tabular(self.p, self.caps, ("mean", "median")))

    def test_outcomes_at_full_budget(self):
        self.assertEqual(self.p.curve(self.b, 2, "mean"), ([0, 2, 4, 4], 1))
        panel = next(self.p.source_counts())["curves"]["mean"]
        self.assertEqual(panel["unreachable_at_all_tasks"], 2)
        self.assertEqual(self.p.curve(self.b, 2, "borda"), ([0, 0, 0, 7], 0))

    def test_missing_duplicate_and_invalid_rows_fail(self):
        cases = [self.rows[1:], self.rows + self.rows[:1],
                 [Case("test", "a", 2, "mean", "optimal", 0), *self.rows[1:]],
                 [Case("test", "a", 2, "mean", "unreachable", 1), *self.rows[1:]]]
        for rows in cases:
            with self.subTest(rows=rows[:1]):
                with self.assertRaises(ValueError):
                    Primary([self.b], self.caps, rows)

    def test_monotonicity_is_checked(self):
        rows = [r if (r.entrant, r.rule, r.cap) != ("a", "mean", 10)
                else Case("test", "a", 10, "mean", "unreachable") for r in self.rows]
        with self.assertRaisesRegex(ValueError, "increase"):
            Primary([self.b], self.caps, rows)

    def test_rank_ties_start_at_highest_tied_position(self):
        validate_ranks([3, 1, 4, 1], "test")
        with self.assertRaisesRegex(ValueError, "competition rank"):
            validate_ranks([3, 2, 4, 2], "test")
        with self.assertRaisesRegex(ValueError, "competition rank"):
            validate_ranks([1, 1, 2, 4], "test")

    def test_cap_interval_endpoints_are_inclusive_lattice_points(self):
        self.assertEqual(list(exact_intervals(((Q+1, 20_000, 5), (Q+1, Q+1, 10)), 2)),
                         [(0, 4, INF, INF), (5, 9, 2, INF), (10, 19_999, 2, 2), (20_000, 20_000, 1, 2)])

    def test_positive_monte_carlo_se_never_rounds_to_zero(self):
        self.assertEqual(mc_se_cell(0.0), "0.00")
        self.assertEqual(mc_se_cell(0.00003), r"$<0.01$")
        self.assertEqual(mc_se_cell(0.0004), "0.04")

    def test_tex_escape(self):
        self.assertEqual(escape_tex(r"Model_#&"), r"Model\_\#\&")

    def test_unresolved_not_plotted_as_impossible(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "no.pdf"
            with self.assertRaisesRegex(ValueError, "fully resolved"):
                draw_reach(self.p, (2,), out, width_tex_pt=395, min_type_tex_pt=9)
            self.assertFalse(out.exists())

    def test_reversal_joint_and_infeasible_witnesses(self):
        def row(e, d, m, n, m_joint, n_joint):
            return Reversal("test", e, d, m, n, m_joint, n_joint)

        board = Board("test", "Test Board", 3, "tests", ("a", "b", "c"))
        rows = [row("a", 20, True, False, True, False), row("a", 100, True, True, True, True),
                row("b", 20, True, True, True, False), row("b", 100, True, True, True, False),
                row("c", 20, False, False, False, False), row("c", 100, False, False, False, False)]
        limited, full = summarize([board], rows)
        self.assertEqual(limited["mean_only"], 1)
        self.assertEqual(limited["reversal_needs_infeasibility"], 1)
        self.assertEqual(full["reversal_joint"], 1)
        self.assertEqual(full["reversal_needs_infeasibility"], 1)
        self.assertEqual(full["no_difference"], 1)
        with self.assertRaisesRegex(ValueError, "nesting"):
            summarize([board], [*rows[:1], row("a", 100, False, True, False, True), *rows[2:]])

    def test_vector_asset(self):
        import pymupdf

        boards = (
            Board("test-a", "Longer Board Label", 57, "subjects", self.b.matched),
            Board("test-b", "Another Leaderboard", 6, "tests", self.b.matched),
        )
        rows = [r if r.status != "unresolved" else Case(r.board, r.entrant, r.cap, r.rule, "unreachable")
                for b in boards for r in fixture(b)]
        data = Primary(boards, self.caps, rows)
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "test.pdf"
            draw_reach(data, self.caps, out, width_tex_pt=395, min_type_tex_pt=9)
            self.assertGreater(check_artwork(out, 396, 8), 9)
            with self.assertRaisesRegex(ValueError, "below"):
                check_artwork(out, 190.08, 8)
            with pymupdf.open(out) as doc:
                self.assertEqual(len(doc), 1)
                page = doc[0]
                self.assertAlmostEqual(page.rect.width, 395 * 72 / 72.27, places=2)
                self.assertFalse(page.get_images())
                text = page.get_text()
                self.assertIn("Another Leaderboard (n = 7): budget in tests", text)
                self.assertIn("57", text)
                spans = [s for b in page.get_text("dict")["blocks"] for line in b["lines"] for s in line["spans"]]
                self.assertGreaterEqual(min(s["size"] for s in spans), 9 * 72 / 72.27)


if __name__ == "__main__":
    unittest.main()
