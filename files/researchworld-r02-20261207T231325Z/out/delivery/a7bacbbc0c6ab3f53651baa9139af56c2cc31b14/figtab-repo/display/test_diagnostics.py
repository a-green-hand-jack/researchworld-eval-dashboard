"""Test rare-face diagnostics with unequal, watermarked rendering sentinels."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pymupdf

import diagnostics

HERE = Path(__file__).resolve().parent
AUDIT = Path.home() / ".agents/skills/figtab-statistical-displays/scripts/audit_panels.py"
CA = "D10-P03-N399-FAR"
CB = "D10-P03-N099-FAR"
SPEC = {
    (CA, "levels"): [
        ("P/C_I", -.19, 91, None, None), ("F20/C_I", 0, 93, None, None), ("S/C_I", .19, 95, None, None),
        ("P/C_B", .81, 75, None, None), ("F20/C_B", 1, 81, None, None), ("S/C_B", 1.19, 88, None, None),
        ("P/C_marginal", 1.81, 89, None, None), ("F20/C_marginal", 2, 92, None, None),
        ("S/C_marginal", 2.19, 94, None, None),
    ],
    (CB, "levels"): [
        ("P/V_I", -.19, 1, None, None), ("S/V_I", 0, 3, None, None), ("B/V_I", .19, 1, None, None),
        ("P/V_B", .81, 55, None, None), ("S/V_B", 1, 90, None, None), ("B/V_B", 1.19, 90, None, None),
    ],
    (CA, "paired"): [("S-P/C_B", 0, 13, 8, 17)],
    (CB, "paired"): [("B-P/V_I", 0, 0, None, None), ("B-P/V_B", 1, 35, 30, 42)],
}


def units(x):
    return None if x is None else x / 100 * 100


def fixture_input():
    result = dict(source={"stage": "fixture", "revision": "none", "locator": "local sentinels"},
                  levels=[], contrasts=[], interior_identity=dict(cell=CB, locator="fixture:identity",
                      outcome_checked=201, probe_checked=1037, outcome_mismatches=0, probe_mismatches=0))
    for (cell, p), marks in SPEC.items():
        for key, _, v, lo, hi in marks:
            if (p, key) == ("paired", "B-P/V_I"):
                continue
            contrast, metric = key.split("/")
            dst = "levels" if p == "levels" else "contrasts"
            row = dict(cell=cell, contrast=contrast, metric=metric, estimate=v / 100,
                       lo=None if lo is None else lo / 100, hi=None if hi is None else hi / 100,
                       uncertainty="ci" if lo is not None else "none",
                       method="sentinel paired CI" if lo is not None else "none",
                       family="cover-blind-2" if p == "paired" else "context",
                       locator=f"fixture:{cell}:{key}", planned=11, eligible=11, attempted=11, used=11)
            result[dst].append(row)
    return result


def expected_ledger():
    panels = []
    for (cell, kind), specs in SPEC.items():
        extent = units(42) * 1.12
        xhi = 3 if (cell, kind) == (CA, "levels") else (1 if cell == CA else 2)
        axes = {"x": dict(min=-.53, max=xhi - .47, scale="linear", unit="metric slot"),
                "y": dict(min=-4 if kind == "levels" else -extent,
                          max=104 if kind == "levels" else extent, scale="linear",
                          unit="percent" if kind == "levels" else "percentage points")}
        marks = []
        for key, x, v, lo, hi in specs:
            exact = (kind, key) == ("paired", "B-P/V_I")
            n = 0 if exact else 11
            marks.append(dict(id=key, x=x, y=units(v), lo=units(lo), hi=units(hi),
                              planned=n, eligible=n, attempted=n, used=n, events=None,
                              unit="independent simulation block", display="main",
                              layer="analytic" if exact else "observed", series=key.split("/")[0], slice=cell,
                              uncertainty="ci" if lo is not None else "none",
                              method="sentinel paired CI" if lo is not None else "none",
                              note="exact agreement on the relative interior; sample checks in identity ledger" if exact else ""))
        panels.append(dict(id=f"{cell}/{kind}", axis=axes, marks=marks))
    return dict(panels=panels)


class DiagnosticsTest(unittest.TestCase):
    def test_reject_unverified_identity(self):
        doc = fixture_input()
        for field, value in (("outcome_checked", 0), ("probe_mismatches", 1)):
            corrupt = copy.deepcopy(doc)
            corrupt["interior_identity"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Unverified exact"):
                diagnostics.read_input(corrupt, True)

    def test_vector_and_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            inp, expected = out / "fixture.json", out / "expected.json"
            inp.write_text(json.dumps(fixture_input()))
            expected.write_text(json.dumps(expected_ledger()))
            subprocess.run([sys.executable, str(HERE / "diagnostics.py"), str(inp), str(out), "--fixture"], check=True)
            drawn = out / "diagnostic-panels-observed.json"
            if AUDIT.exists():
                res = subprocess.run([sys.executable, str(AUDIT), str(expected), str(drawn)], check=True,
                                     capture_output=True, text=True)
                self.assertEqual(json.loads(res.stdout)["marks_compared"], 18)
            self.assertEqual(json.loads(drawn.read_text())["interior_identity"]["probe_checked"], 1037)
            with pymupdf.open(out / "protection-and-blindness.pdf") as pdf:
                text = pdf[0].get_text()
                self.assertIn("(exact)", text)
                self.assertIn("TEST FIXTURE", text)
                self.assertEqual(pdf[0].rect.width, 396)


if __name__ == "__main__":
    unittest.main()
