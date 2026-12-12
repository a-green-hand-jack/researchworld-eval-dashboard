"""Fixture-only tests for appendices; no test values are delivered as evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from public import Estimate
from tables import ResultCase, ResultRow, escape, number, write_results


class AppendixTableTest(unittest.TestCase):
    def test_monte_carlo(self):
        rows = [ResultRow("priority", .20, .97, Estimate(.97, .96, .98), None, None, 0, 0),
                ResultRow("centered", .22, .96, Estimate(.96, .95, .97),
                          .02, Estimate(.02, .01, .04), 0, 2)]
        case = ResultCase("Mock & test", 200, 16, 1_000, rows)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "mc.tex"
            write_results([case], path, title="Mock results", label="tab:mock")
            tex = path.read_text()
        self.assertIn(r"\begin{longtable}", tex)
        self.assertIn(r"\caption[Mock results]", tex)
        self.assertIn(r"Mock \& test", tex)
        self.assertIn(r"1,000 audits", tex)
        self.assertIn(r"\(2.000\) [\(1.000\), \(4.000\)]", tex)
        self.assertIn("0 / 2", tex)
        self.assertIn(r"\endfirsthead", tex)

    def test_exact_and_no_confidence_intervals(self):
        rows = [ResultRow("priority", .20, .97, None, None, None, .125, .045)]
        case = ResultCase("Exact fixture", 6, 2, None, rows)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "exact.tex"
            write_results([case], path, title="Exact fixture", label="tab:exact-mock")
            tex = path.read_text()
        self.assertNotIn("Monte Carlo", tex)
        self.assertIn(r"\(12.50\) / \(4.50\)", tex)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            ResultCase("Missing empirical MC intervals", 6, 2, 100, rows)

    def test_escaping_and_signed_zero(self):
        self.assertEqual(escape(r"x_{5}%"), r"x\_\{5\}\%")
        self.assertEqual(number(-.0001), r"\(0.00\)")


if __name__ == "__main__":
    unittest.main()
