"""Table fixtures are engineering checks, not data or scientific results."""
import unittest

from table_body import Cell, Column, render


class KeyedTableTests(unittest.TestCase):
    def setUp(self):
        self.cols = (
            Column("label", "Board", "text", "display name", "l"),
            Column("reach", "Target", "fraction", "targets", group="Refit"),
            Column("gap", "Gap", "interval", "score", group="Refit", precision=2),
        )
        self.cells = {
            "label": Cell("[Graph_stress] Research & test (10%)", "fixture/board"),
            "reach": Cell((0, 4), "fixture/zero"),
            "gap": Cell((-0.2, 0.1), "fixture/negative-interval"),
        }

    def test_key_order_rounding_and_escaping(self):
        alt = dict(self.cells, reach=Cell(None, "fixture/deadline", "timeout", "engineering case"))
        text, ledger = render(self.cols, ["a", "b"], [("b", alt), ("a", self.cells)])
        self.assertIn(r"\multicolumn{2}{c}{Refit}", text)
        self.assertIn(r"\cmidrule(lr){2-3}", text)
        self.assertIn(r"{[Graph\_stress] Research \& test (10\%)} & 0/4 & [\ensuremath{-}0.20, 0.10]", text)
        self.assertIn("Timeout", text)
        self.assertEqual(ledger[1]["header"], ["Refit", "Target"])
        self.assertEqual(ledger[2]["value"], (-.2, .1))
        self.assertEqual(ledger[4]["status"], "timeout")

    def test_duplicate_or_missing_keys_are_errors(self):
        with self.assertRaisesRegex(ValueError, "duplicate or unexpected row"):
            render(self.cols, ["a"], [("a", self.cells), ("a", self.cells)])
        with self.assertRaisesRegex(ValueError, "missing expected rows"):
            render(self.cols, ["a", "b"], [("a", self.cells)])
        with self.assertRaisesRegex(ValueError, "field mismatch"):
            render(self.cols, ["a"], [("a", {"label": self.cells["label"]})])

    def test_absent_and_zero_distinct(self):
        with self.assertRaisesRegex(ValueError, "unavailable cell"):
            render(self.cols, ["a"], [("a", dict(self.cells, gap=Cell(0, "fixture/missing", "not_run")))])
        with self.assertRaisesRegex(ValueError, "incompatible value"):
            render(self.cols, ["a"], [("a", dict(self.cells, reach=Cell((0, 0), "fixture/empty")))])


if __name__ == "__main__":
    unittest.main()
