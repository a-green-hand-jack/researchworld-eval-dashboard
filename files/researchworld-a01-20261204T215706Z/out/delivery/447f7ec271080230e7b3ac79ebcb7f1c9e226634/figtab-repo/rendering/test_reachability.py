"""Small, artificial assertions for display code only; never paper evidence."""

import tempfile
import unittest
from pathlib import Path

from reachability import PAIR_OUTCOMES, RULES, Budget, Case, Panel


class TestDisplayCounts(unittest.TestCase):
    def setUp(self):
        self.ids = ("a", "b", "c", "d", "e", "f", "g")
        zero, two, max_tasks = (Budget("finite", k) for k in (0, 2, 6))
        impossible, unknown = Budget("impossible"), Budget("unresolved")
        inputs = (
            (max_tasks, impossible, zero),
            (two, max_tasks, zero),
            (two, two, zero),
            (max_tasks, two, zero),
            (impossible, max_tasks, zero),
            (impossible, impossible, zero),
            (unknown, two, zero),
        )
        self.cases = [Case(entrant, rule, b)
                      for entrant, budgets in zip(self.ids, inputs, strict=True)
                      for rule, b in zip(RULES, budgets, strict=True)]
        self.panel = Panel(6, self.ids, self.cases)

    def test_all_pair_categories(self):
        counts = self.panel.paired_counts()
        self.assertEqual(counts[("mean", "median")], dict.fromkeys(PAIR_OUTCOMES, 1))
        self.assertTrue(all(sum(comparison.values()) == len(self.ids)
                            for comparison in counts.values()))

    def test_endpoints_distinguish_maximum_finite_and_impossible(self):
        mean = self.panel.curve("mean")
        self.assertEqual(mean.reach, (0, 0, 2, 2, 2, 2, 4))
        self.assertEqual(mean.possible, (1, 1, 3, 3, 3, 3, 5))
        self.assertEqual((mean.impossible, mean.unresolved), (2, 1))
        self.assertEqual(self.panel.curve("borda").reach, (7,) * 7)

    def test_duplicates_and_losses_are_errors(self):
        with self.assertRaisesRegex(ValueError, "duplicate case"):
            Panel(6, self.ids, self.cases + self.cases[:1])
        with self.assertRaisesRegex(ValueError, "missing 3 cases"):
            Panel(6, self.ids, self.cases[3:])
        with self.assertRaisesRegex(ValueError, "unexpected case"):
            Panel(6, self.ids[1:], self.cases)

    def test_nonfinite_codes_do_not_accept_numeric_sentinels(self):
        for b in (Budget("impossible", 6), Budget("unresolved", 2), Budget("finite", None),
                  Budget("finite", 7), Budget("finite", True), Budget("finite", -1)):
            with self.subTest(b=b), self.assertRaises(ValueError):
                b.validate(6)

    def test_bounds_for_a_verified_all_task_win_with_unresolved_minimum(self):
        from panels import BoardRow, draw_reachability
        import pymupdf

        cells = [Case(c.entrant, c.rule, Budget("unresolved", lb=3, ub=6))
                 if c.budget.status == "unresolved" else c for c in self.cases]
        panel = Panel(6, self.ids, cells)
        curve = panel.curve("mean")
        self.assertEqual(curve.reach, (0, 0, 2, 2, 2, 2, 5))
        self.assertEqual(curve.possible, (0, 0, 2, 3, 3, 3, 5))
        self.assertEqual(curve.reach[-1] + curve.impossible, len(self.ids))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bounded.pdf"
            draw_reachability([BoardRow("Test", [panel])], ["Test cap"], p,
                              width_in=6.75, min_font_pt=9)
            with pymupdf.open(p) as pdf:
                self.assertIn("Bounds for unresolved minima", pdf[0].get_text())

    def test_paired_table_labels_and_unresolved(self):
        from paired_table import paired_table
        from reachability import BoardRow

        table = paired_table([BoardRow("Test & board", [self.panel])], ["2"],
                             pairs=[("mean", "median")])
        self.assertIn(r"Test \& board", table)
        self.assertIn(r"Finite & $\infty$ & Unresolved", table)
        self.assertIn(r"2 & Mean / median & 1 & 1 & 1 & 1 & 1 & 1 & 1", table)

    def test_plot_rejects_unresolved_all_task_reachability(self):
        from panels import BoardRow, draw_reachability

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "test.pdf"
            with self.assertRaisesRegex(ValueError, "unresolved"):
                draw_reachability([BoardRow("Test", [self.panel])], ["Test cap"], output,
                                  width_in=6.75, min_font_pt=9)
            self.assertFalse(output.exists())

    def test_vector_plot_readable_at_declared_width(self):
        import pymupdf
        from panels import BoardRow, draw_reachability

        def cell(m, cap_idx):
            return Panel(m, self.ids, [
                Case(e, rule, Budget("finite", k) if k <= m else Budget("impossible"))
                for i, e in enumerate(self.ids) for j, rule in enumerate(RULES)
                for k in [round(m * max(0, i + j - cap_idx) / 6)]
            ])

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "test.pdf"
            rows = [BoardRow(name, [cell(m, i) for i in range(3)])
                    for name, m in [("HELM MMLU", 57), ("Open LLM Leaderboard", 6)]]
            draw_reachability(rows, ["2 points", "5 points", "10 points"], output,
                              width_in=6.75, min_font_pt=9)
            with pymupdf.open(output) as pdf:
                self.assertEqual(len(pdf), 1)
                p = pdf[0]
                self.assertAlmostEqual(p.rect.width / 72, 6.75, places=4)
                self.assertFalse(p.get_image_info())
                self.assertTrue(p.get_fonts())
                for xref, _, subtype, *_ in p.get_fonts():
                    self.assertEqual(subtype, "Type1")
                    self.assertTrue(pdf.extract_font(xref)[-1])
                text = p.get_text()
                for s in ("Mean", "Median", "Borda", *[r.name for r in rows],
                          "2 points", "5 points", "10 points", "100%", "57", "6", "sole first"):
                    self.assertIn(s, text)
                spans = [span for block in p.get_text("dict")["blocks"]
                         for line in block["lines"] for span in line["spans"]]
                for s in spans:
                    self.assertGreaterEqual(s["size"], 9 - 1e-3, s)
                    self.assertTrue(p.rect.contains(pymupdf.Rect(s["bbox"])), s)
                strokes = [d["width"] for d in p.get_drawings() if d["width"] is not None]
                self.assertTrue(strokes)
                self.assertGreaterEqual(min(strokes), 0.5 - 1e-3)


if __name__ == "__main__":
    unittest.main()
