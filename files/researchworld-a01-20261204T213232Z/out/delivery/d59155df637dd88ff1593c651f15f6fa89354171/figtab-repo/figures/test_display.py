"""Synthetic invariants for the renderer; no figures are delivered from tests."""

from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .audit_vector import audit
from .breadth import Case, Outcome, Pair, Panel, RULES, Status, compare
from .latex import BoardScope, figure_float, scope_tabular, table_float
from .reachability import BoardPanel, FigureSize, paired_tabular, render_curves


U = Outcome(Status.UNREACHABLE)
X = Outcome(Status.UNRESOLVED)
D1, D2, D3 = map(Fraction, (2, 5, 10))


def finite(k):
    return Outcome(Status.FINITE, k)


def test_rows():
    outcomes = {
        "e0": [(finite(0), finite(1), U), (finite(0), finite(1), U), (finite(0), finite(1), finite(3))],
        "e1": [(U, finite(6), X), (finite(4), finite(2), U), (finite(2), finite(2), finite(1))],
        "e2": [(U, U, U), (U, U, U), (U, U, U)],
    }
    return [Case(e, r, d, o)
            for e, capped in outcomes.items()
            for d, row in zip((D1, D2, D3), capped, strict=True)
            for r, o in zip(RULES, row, strict=True)]


def test_panel():
    return Panel(6, ("e0", "e1", "e2"), (D1, D2, D3), test_rows())


class BreadthTests(unittest.TestCase):
    def test_outcome_invariant(self):
        for k in (None, -1, 1.5, True):
            with self.subTest(value=k), self.assertRaises(ValueError):
                finite(k)
        with self.assertRaises(ValueError):
            Outcome(Status.UNREACHABLE, 6)

    def test_all_pair_states(self):
        states = {
            (finite(1), finite(2)): Pair.LEFT_FEWER,
            (finite(1), finite(1)): Pair.FINITE_TIE,
            (finite(2), finite(1)): Pair.RIGHT_FEWER,
            (finite(1), U): Pair.LEFT_ONLY,
            (U, finite(1)): Pair.RIGHT_ONLY,
            (U, U): Pair.NEITHER,
            (U, X): Pair.UNRESOLVED,
            (finite(1), X): Pair.UNRESOLVED,
            (X, X): Pair.UNRESOLVED,
        }
        for outcomes, pair in states.items():
            with self.subTest(outcomes=outcomes):
                self.assertEqual(compare(*outcomes), pair)

    def test_reachability_and_paired_denominators(self):
        p = test_panel()
        r = p.reachability("mean", D1)
        self.assertEqual(r.certified, (1,) * 7)
        self.assertEqual(r.unreachable, 2)
        r = p.reachability("median", D1)
        self.assertEqual(r.certified, (0, 1, 1, 1, 1, 1, 2))
        r = p.reachability("borda", D1)
        self.assertEqual(r.certified, (0,) * 7)
        self.assertEqual(r.possible, (1,) * 7)
        self.assertEqual((r.unreachable, r.undetermined_at_full_budget, r.n), (2, 1, 3))
        compared = p.paired("mean", "median", D1)
        self.assertEqual(sum(compared.values()), 3)
        self.assertEqual(compared[Pair.LEFT_FEWER], 1)
        self.assertEqual(compared[Pair.RIGHT_ONLY], 1)
        self.assertEqual(compared[Pair.NEITHER], 1)

    def test_bounded_optima_and_full_budget_verification(self):
        out = Outcome(Status.UNRESOLVED, lower=2, upper=6)
        p = Panel(6, ("e0",), (D1,), [Case("e0", r, D1, out) for r in RULES])
        r = p.reachability("mean", D1)
        self.assertEqual(r.certified, (0, 0, 0, 0, 0, 0, 1))
        self.assertEqual(r.possible, (0, 0, 1, 1, 1, 1, 1))
        self.assertTrue(r.has_band)
        self.assertEqual(r.undetermined_at_full_budget, 0)
        self.assertEqual(compare(out, U), Pair.LEFT_ONLY)
        self.assertEqual(compare(U, out), Pair.RIGHT_ONLY)
        self.assertEqual(compare(out, finite(1)), Pair.RIGHT_FEWER)
        self.assertEqual(compare(finite(1), out), Pair.LEFT_FEWER)
        self.assertEqual(compare(out, finite(2)), Pair.UNRESOLVED)
        self.assertEqual(compare(out, out), Pair.UNRESOLVED)
        self.assertEqual(compare(Outcome(Status.UNRESOLVED, lower=2), finite(1)), Pair.UNRESOLVED)
        story_case = Outcome(Status.UNRESOLVED, lower=3, upper=6)
        p = Panel(6, ("e0",), (D1,), [Case("e0", r, D1, story_case) for r in RULES])
        r = p.reachability("mean", D1)
        self.assertEqual(r.certified, (0, 0, 0, 0, 0, 0, 1))
        self.assertEqual(r.possible, (0, 0, 0, 1, 1, 1, 1))
        self.assertTrue(r.has_band)
        self.assertEqual(compare(story_case, finite(2)), Pair.RIGHT_FEWER)

    def test_missing_duplicate_nonmonotone(self):
        cases = test_rows()
        args = (6, ("e0", "e1", "e2"), (D1, D2, D3))
        with self.assertRaisesRegex(ValueError, "Missing"):
            Panel(*args, cases[:-1])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            Panel(*args, [*cases, cases[0]])
        with self.assertRaisesRegex(ValueError, "Increased"):
            Panel(*args, [Case("e0", "mean", D1, finite(0)),
                          *[Case(c.entrant, c.rule, c.cap, finite(1))
                            if c.entrant == "e0" and c.rule == "mean" else c for c in cases[1:]]])

    def test_scope_float_keeps_units_and_label(self):
        s = BoardScope("Test A&B", "v1", "subjects", 6, "0–100", "run_id", 4, 3, (1, 2, 1), "4/4 match")
        t = BoardScope("Test 2", "v2", "tests", 3, "0–1", "eval_id", 5, 2, (1, 1, 1), "5/5 match")
        table = table_float(scope_tabular([s, t]), "tab:scope", "A scope test.")
        self.assertIn(r"\textbf{Test A\&B}", table)
        self.assertIn(r"run\_id", table)
        self.assertLess(table.index(r"\caption"), table.index(r"\begin{tabularx}"))
        fig = figure_float("figures/assets/test.pdf", "fig:test", "A caption.")
        self.assertIn(r"\includegraphics[width=\linewidth]", fig)
        self.assertLess(fig.index(r"\includegraphics"), fig.index(r"\caption"))

    def test_zoom_keeps_zero_percent_labels_and_rejects_clipping(self):
        board = BoardPanel("Test board", test_panel())
        key = (board.name, D1)
        with TemporaryDirectory() as d:
            pdf = Path(d) / "zoom.pdf"
            size = FigureSize(397.485, 8)
            render_curves((board,), (D1,), size, pdf, zoom_percent_ticks={key: (0, 35, 70)})
            audit(pdf, 397.485, 8, ("0%", "35%", "70%", "Test board"))
            with self.assertRaisesRegex(ValueError, "excludes"):
                render_curves((board,), (D1,), size, pdf, zoom_percent_ticks={key: (0, 25, 50)})
            with self.assertRaisesRegex(ValueError, "from zero"):
                render_curves((board,), (D1,), size, pdf, zoom_percent_ticks={key: (35, 70)})

    def test_pdf_and_tex(self):
        board = BoardPanel("Test board", test_panel())
        table = paired_tabular((board,), (D1,))
        self.assertIn("Mean--Median & 3 & 1 & 0 & 0 & 0 & 1 & 1 & 0", table)
        self.assertNotIn("resizebox", table)
        with TemporaryDirectory() as d:
            a = Path(d) / "a.pdf"
            b = Path(d) / "b.pdf"
            for f in (a, b):
                render_curves((board, board), (D1, D2, D3), FigureSize(397.485, 8), f)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            report = audit(a, 397.485, 8, ("Optimization bounds", "Test board", "10 points", "100%"))
            self.assertGreater(report["min_placed_font_tex_pt"], 8)
            with self.assertRaisesRegex(ValueError, "minimum"):
                audit(a, 220, 8)


if __name__ == "__main__":
    unittest.main()
