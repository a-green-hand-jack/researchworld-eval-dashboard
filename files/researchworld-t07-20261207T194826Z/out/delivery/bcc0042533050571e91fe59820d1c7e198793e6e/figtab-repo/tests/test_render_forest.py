"""Display plumbing only: fixture values below are not empirical estimates."""

import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path

from render_forest import index_marks, render


def fixture():
    return {
        "snapshot": "renderer-fixture-not-results",
        "layout": {"width_bp": 370, "height_bp": 145, "font_bp": 9},
        "panels": {"fixture": {
            "unit": "fixture units", "population": "renderer fixture only",
            "independent_unit": "fixture bundle", "title": "Rendering fixture",
            "xlabel": "Fixture contrast (not evidence)",
            "references": [{"value": 0, "kind": "zero"}, {"value": 0.5, "kind": "margin"}],
            "rows": [{"point": "negative", "label": "A longer fixture label"},
                     {"point": "none", "label": "Unsupported", "separator_before": True}],
            "series": {"paired": {
                "quantity": "estimate", "contrast": "fixture A minus fixture B",
                "points": ["negative", "none"], "support": "fixture counts only",
                "interval": "ci", "scope": "pointwise", "level": 0.95,
                "method": "fixture endpoints (not estimated)",
            }}},
        },
        "marks": [
            {"panel": "fixture", "series": "paired", "point": "negative",
             "snapshot": "renderer-fixture-not-results", "status": "measured",
             "estimate": -0.2, "lower": -0.6, "upper": -0.4,
             "n_independent": 4, "n_eligible": 5, "n_evaluated": 5},
            {"panel": "fixture", "series": "paired", "point": "none",
             "snapshot": "renderer-fixture-not-results", "status": "no_support",
             "n_eligible": 0, "n_evaluated": 0},
        ],
    }


class TestForest(unittest.TestCase):
    def test_pdf_and_ledgers(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            render(fixture(), out, "fixture")
            pdf = (out / "fixture.pdf").read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-"))
            with (out / "fixture-points.csv").open(newline="") as file:
                measured, unsupported = list(csv.DictReader(file))
            self.assertEqual((measured["estimate"], measured["lower"], measured["upper"]), ("-0.2", "-0.6", "-0.4"))
            self.assertEqual((unsupported["estimate"], unsupported["status"], unsupported["n_evaluated"]),
                             ("", "no_support", "0"))
            axes = json.loads((out / "fixture-panels.json").read_text())["panels"]["fixture"]
            self.assertLess(axes["y_min"], -0.6)
            self.assertGreater(axes["y_max"], 0.5)

    def test_no_implicit_rows(self):
        doc = fixture()
        doc["marks"].pop()
        with self.assertRaisesRegex(ValueError, "missing marks"):
            index_marks(doc)
        doc = fixture()
        doc["marks"].append(doc["marks"][0])
        with self.assertRaisesRegex(ValueError, "duplicate mark"):
            index_marks(doc)

    def test_bad_or_stale_data(self):
        for overrides, message in [
            ({"snapshot": "stale"}, "stale snapshot"),
            ({"lower": 0.7}, "reversed endpoints"),
            ({"estimate": float("nan")}, "nonfinite"),
            ({"n_evaluated": 6}, "evaluated > eligible"),
        ]:
            doc = copy.deepcopy(fixture())
            doc["marks"][0].update(overrides)
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError, message):
                index_marks(doc)
        doc = fixture()
        doc["marks"][1]["estimate"] = 0
        with self.assertRaisesRegex(ValueError, "no values"):
            index_marks(doc)


if __name__ == "__main__":
    unittest.main()
