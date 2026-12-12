"""Test-only layout checks; test fixtures never enter the output directories."""

from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf

from display import Estimate
from heterogeneity import CaseFrequency, joint_counts, joint_frequency_figure
from tabular import count, estimate, tabular
from primary import (CurvePoint, Fidelity, FidelityPanel, RerunPanel, SelectorPanel,
                     fidelity_figure, rerun_figure, selector_figure)


def interval(point, low, high):
    return Estimate(point, low, high, "fixture interval")


class PrimaryLayouts(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = Path(self.tmp.name) / "layout-test.pdf"

    def check_pdf(self, required_labels):
        with pymupdf.open(self.pdf) as doc:
            self.assertEqual(len(doc), 1)
            page = doc[0]
            self.assertAlmostEqual(page.rect.width, 396)
            spans = [s for b in page.get_text("dict")["blocks"]
                     for line in b.get("lines", []) for s in line["spans"]]
            self.assertGreaterEqual(min(s["size"] for s in spans), 8.49)
            for span in spans:
                self.assertTrue(page.rect.contains(pymupdf.Rect(span["bbox"])), span)
            for label in required_labels:
                self.assertTrue(page.search_for(label), label)

    def test_fidelity(self):
        rows = [Fidelity("kernel", 2465, interval(0.05, 0.01, 0.13), interval(1.0, 0.99, 1.0)),
                Fidelity("kernel", 9761, interval(0, 0, 0.005), interval(0.9, 0.82, 0.95)),
                Fidelity("kernel", 29217, Estimate(None), Estimate(0.0)),
                Fidelity("permutation", 9761, interval(0.03, 0.01, 0.07), Estimate(1.0))]
        fidelity_figure([FidelityPanel("Fixture cell A", 9761, rows), FidelityPanel("Fixture cell B", None, rows)], self.pdf)
        self.check_pdf(["Strict display risk", "Coverage", "Fixture cell B", "Hard cap", "Dense KernelSHAP"])

    def test_rerun(self):
        rows = [RerunPanel("Fixture cell A", interval(0.845, 0.75, 0.90), interval(0.002, 0, 0.006),
                           interval(0.0025, 0, 0.007), interval(0.02, 0.004, 0.034)),
                RerunPanel("Fixture cell B", interval(0, 0, 0.002), interval(0, 0, 0.001),
                           Estimate(None), interval(0, 0, 0.002))]
        rerun_figure(rows, self.pdf)
        self.check_pdf(["Wrong agreement / all pairs", "Wrong / agreeing pairs", "Wrong / single-call displays",
                        "Agreement / all pairs (%)", "84.5 [75.0, 90.0]"])

    def test_selectors(self):
        track = [CurvePoint(0.50, interval(0.03, 0.02, 0.044), "50%"),
                 CurvePoint(0.80, Estimate(None), "80%"),
                 CurvePoint(0.85, interval(0.05, 0.04, 0.07), "accept-all")]
        rows = [SelectorPanel("Fixture cell A", {"margin": track, "split_score": track}, interval(-0.005, -0.013, 0.002)),
                SelectorPanel("Fixture cell B", {"margin": track, "split_agreement": track}, Estimate(None))]
        selector_figure(rows, self.pdf)
        self.check_pdf(["−0.50 [−1.30, +0.20]", "not estimable", "Coverage of scheduled episodes",
                        "split score − margin", "Strict display risk"])

    def test_heterogeneity_observed_support(self):
        cases = [CaseFrequency(32, 28, 2, 1, 1, "unique"),
                 CaseFrequency(16, 14, 1, 1, 0, "unique"),
                 CaseFrequency(32, 0, 0, 0, 32, "no_reason"),
                 CaseFrequency(32, 16, 16, 0, 0, "tied")]
        xs = joint_counts(cases)
        self.assertEqual(xs[Fraction(1, 16), Fraction(1, 16), "unique"], 2)
        self.assertEqual(xs[Fraction(0), Fraction(1), "no_reason"], 1)
        with self.assertRaises(ValueError):
            CaseFrequency(32, 32, 1, 0, 0, "tied")
        cells = {(k, c): cases for k in ("kernel", "permutation", "leverage") for c in (100, 300, 900)}
        joint_frequency_figure(cells, self.pdf)
        self.check_pdf(["Nondisplays / scheduled calls", "Wrong displays / scheduled calls",
                        "Exact reason status", "No reason", "900 rows"])

    def test_table_renderable_fragment(self):
        path = self.pdf.with_suffix(".tex")
        tabular(path, "lrr", ["Method", r"Risk (\%)", "Displays"],
                [["A", estimate(Estimate(None)), count(0)],
                 ["B", estimate(interval(0, 0, 0.00001), unit="percent"), count(5000)]],
                comment="Test-only fixture")
        text = path.read_text()
        self.assertIn(r"A & \textemdash{} & 0 \\", text)
        self.assertIn(r"B & 0 [0, $1\times 10^{-3}$] & 5,000", text)
        self.assertNotIn(r"\caption", text)


if __name__ == "__main__":
    unittest.main()
