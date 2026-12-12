"""Table fixtures exercise display validation; no values are from the study."""

import copy
import unittest

from render_table import render


def fixture():
    snapshot = "table-fixture-not-results"
    col = {"digits": 2, "format": "estimate", "group": "Level & direction", "unit": "fixture pp"}
    return {
        "snapshot": snapshot,
        "stub": "Workflow",
        "rows": [{"id": "first", "label": "Under_score 100%"},
                 {"id": "second", "label": "[A long fixture label]\n[Continuation & note]",
                  "separator_before": True}],
        "columns": [
            {**col, "id": "point", "direction": "lower", "label": "First (pp)"},
            {**col, "id": "contrast", "group": "Paired effect", "format": "estimate_ci", "signed": True,
             "direction": "none", "label": "Paired\\effect (pp)"},
        ],
        "cells": [
            {"snapshot": snapshot, "row": "first", "column": "point", "unit": "fixture pp",
             "source_key": "fixture/first/point", "status": "measured", "estimate": 7.523},
            {"snapshot": snapshot, "row": "first", "column": "contrast", "unit": "fixture pp",
             "source_key": "fixture/first/contrast", "status": "measured", "estimate": -1.71234,
             "lower": -2.356, "upper": -0.3},
            {"snapshot": snapshot, "row": "second", "column": "point", "unit": "fixture pp",
             "source_key": "fixture/second/point", "status": "undefined", "reason": "fixture"},
            {"snapshot": snapshot, "row": "second", "column": "contrast", "unit": "fixture pp",
             "source_key": "fixture/second/contrast", "status": "measured", "estimate": -0.000123,
             "lower": -0.6, "upper": 0.7},
        ],
    }


class TestTables(unittest.TestCase):
    def test_tex_and_exact_cell_map(self):
        tex, ledger = render(fixture())
        self.assertIn(r"\cmidrule(lr){2-2} \cmidrule(lr){3-3}", tex)
        self.assertIn(r"Under\_score 100\%", tex)
        self.assertIn(r"\strut [Continuation \& note]", tex)
        self.assertIn(r"First (pp)} $\downarrow$", tex)
        self.assertIn(r"$-1.71\;[-2.36,\,-0.30]$", tex)
        self.assertIn(r"\textit{NA}", tex)
        self.assertIn(r"$0.00\;[-0.60,\,0.70]$", tex)
        self.assertNotIn(r"\caption", tex)
        self.assertEqual(ledger["cells"][1]["header_path"], ["Paired effect", "Paired\\effect (pp)"])
        self.assertEqual(ledger["cells"][1]["estimate"], -1.71234)
        self.assertEqual(ledger["cells"][2]["status"], "undefined")

    def test_rejects_missing_and_misaligned_cells(self):
        for update, message in [({"unit": "hours"}, "unit mismatch"), ({"snapshot": "stale"}, "stale"),
                                ({"upper": -3}, "invalid interval"), ({"column": "point"}, "duplicate cell")]:
            spec = copy.deepcopy(fixture())
            spec["cells"][1].update(update)
            with self.subTest(update=update), self.assertRaisesRegex(ValueError, message):
                render(spec)
        spec = fixture()
        spec["cells"].pop()
        with self.assertRaisesRegex(ValueError, "unfilled planned cells"):
            render(spec)


if __name__ == "__main__":
    unittest.main()
