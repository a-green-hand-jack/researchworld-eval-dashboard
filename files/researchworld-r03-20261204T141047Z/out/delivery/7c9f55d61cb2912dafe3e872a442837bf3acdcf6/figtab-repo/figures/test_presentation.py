"""Renderer-only tests; these artificial inputs are not experiment results."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import pymupdf

from check_pdf import check_pdf
from table import controlled, support


class PresentationTest(unittest.TestCase):
    def render(self, payload, width=5.5, font=9):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        summary = Path(directory.name) / "sample.json"
        output = summary.with_suffix(".pdf")
        summary.write_text(json.dumps({"source": "renderer unit-test fixture", **payload}), encoding="utf-8")
        subprocess.run([sys.executable, str(Path(__file__).with_name("render.py")), str(summary), str(output),
                        "--width-in", str(width), "--font-pt", str(font)], check=True)
        return output

    def test_portability_pdf(self):
        output = self.render({"kind": "portability", "cohort_label": "Fixture cohort", "k": 4,
                              "interaction_margin": 1,
                              "effects": {"row": {"estimate": 1.5, "interval": [0.5, 2.5]},
                                          "blocked": {"estimate": 0.5, "interval": [-0.5, 1.5]},
                                          "interaction": {"estimate": 1, "interval": [-0.4, 2.4]}}})
        check_pdf(output, 5.5, 9)
        with pymupdf.open(output) as pdf:
            self.assertEqual(pdf.metadata["subject"], "renderer unit-test fixture")
            self.assertIn("Lineage-blocked", pdf[0].get_text())
        with self.assertRaisesRegex(ValueError, "smaller than"):
            check_pdf(output, 5, 9)

    def test_budget_pdf_with_unsupported_endpoint(self):
        output = self.render({"kind": "budget", "cohort_label": "Fixture cohort",
                              "policy_label": "Tail selection", "tolerances": [2, 5],
                              "budgets": [{"k": 0, "mae": 6.8, "upper": 8.1},
                                          {"k": 2, "mae": 4.2, "upper": 5.3},
                                          {"k": 4, "mae": 3.5, "upper": 4.2},
                                          {"k": 6, "mae": None, "upper": None}]})
        check_pdf(output, 5.5, 9)
        with pymupdf.open(output) as pdf:
            self.assertIn("Simultaneous upper band", pdf[0].get_text())
            self.assertIn("Attempted probes (k)", pdf[0].get_text())

    def test_gain_pdf_displays_negative_realized_step(self):
        null = {"forecast": None, "realized": None, "alignment": None, "cost": None}
        val = lambda estimate, interval=None: {"estimate": estimate, "interval": interval}
        points = [{"k": 1, "forecast": val(3, [1, 5]), "realized": val(-1, [-3, 1]),
                   "alignment": val(1, [-1, 2]), "cost": val(2, [1, 3])},
                  {"k": 2, **null},
                  {"k": 3, "forecast": val(1), "realized": val(0), "alignment": val(1), "cost": val(1)}]
        output = self.render({"kind": "gain", "cohort_label": "Fixture cohort | blocked replay",
                              "steps": points})
        check_pdf(output, 5.5, 9)
        with pymupdf.open(output) as pdf:
            labels = pdf[0].get_text()
            self.assertIn("Held-out gain", labels)
            self.assertIn("Update cost", labels)

    def test_controlled_escapes_literal_labels_and_separates_gains(self):
        val = {"estimate": 1.2, "interval": [-0.1, 1.4]}
        fragment = controlled({"policies": [{"label": "A & B_1", "macro": val, "tail": None, "families": 7}],
                               "contrasts": [{"label": "A minus B", "macro": val, "tail": None, "families": 7}]})
        self.assertIn(r"A \& B\_1 & $1.20\;[-0.10,\,1.40]$", fragment)
        self.assertIn(r"A minus B & $+1.20\;[-0.10,\,1.40]$", fragment)
        self.assertNotIn(r"\begin{table}", fragment)

    def test_support_never_reports_reference_on_empty_endpoint(self):
        baseline = {"k": 0, "mean_returned": 0, "tasks": 4, "cells": 12, "rows": 3,
                    "families": 2, "matched_noquery_mae": 4.3}
        no_targets = {"k": 4, "mean_returned": 4, "tasks": 0, "cells": 0, "rows": 0,
                      "families": 0, "matched_noquery_mae": None}
        fragment = support({"budgets": [baseline, no_targets]})
        self.assertIn(r"4 & 4.00 & 0 & 0 & 0 & 0 & \textemdash{}", fragment)
        with self.assertRaisesRegex(ValueError, "unsupported matched no-query MAE"):
            support({"budgets": [baseline, {**no_targets, "matched_noquery_mae": 0}]})


if __name__ == "__main__":
    unittest.main()
