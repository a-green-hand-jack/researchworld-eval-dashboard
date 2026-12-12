"""Sentinel fixture for the contrast renderer. No fixture output is research evidence."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pymupdf

import choice

HERE = Path(__file__).resolve().parent
AUDIT = Path.home() / ".agents/skills/figtab-statistical-displays/scripts/audit_panels.py"

# Decouple the selector from the renderer. Each group gives x, estimate, lower, upper
# in DISPLAY units; ensure panel order and orientation are not derived from the plot.
FAR = "D10-P03-N1599-FAR"
OVERLAP = "D10-P03-N1599-OVERLAP"
EXPECTED = {
    (FAR, "coverage"): [
        ("S-F20/C_I", 0, 0, -.25, .5),
        ("S-F20/C_B", 1, 6.25, 7.25, 8),  # Interval intentionally displaced.
    ],
    (OVERLAP, "coverage"): [
        ("S-F20/C_I", -.12, -.75, -1, -.5),
        ("S-P/C_I", .12, 1.25, 1, 1.5),
        ("S-F20/C_B", .88, -2.25, -2.5, -2),
        ("S-P/C_B", 1.12, None, None, None),
    ],
    (FAR, "size"): [
        ("S-F20/V_I", 0, .125, None, None),
        ("S-F20/V_B", 1, -12.5, -13, -12),
    ],
    (OVERLAP, "size"): [
        ("S-F20/V_I", -.12, 0, -.125, .125),
        ("S-P/V_I", .12, .25, .125, .5),
        ("S-F20/V_B", .88, .5, .25, 1),
        ("S-P/V_B", 1.12, -3, -4, -2),
    ],
}


def fixture_input():
    rows = []
    for (cell, _label), marks in EXPECTED.items():
        for mid, _x, value, lo, hi in marks:
            contrast, metric = mid.split("/")
            kind = "none" if lo is None else "ci"
            if (cell, mid) == (OVERLAP, "S-F20/V_I"):
                kind = "bound"
            reason = "sentinel: unavailable interval" if lo is None else ""
            if value is None:
                reason = "sentinel: unresolved pair keys"
            rows.append(dict(cell=cell, contrast=contrast, metric=metric,
                             estimate=None if value is None else value / 100,
                             lo=None if lo is None else lo / 100, hi=None if hi is None else hi / 100,
                             planned=19, eligible=19, attempted=19, used=0 if value is None else 19,
                             uncertainty=kind, method="none" if kind == "none" else f"sentinel {kind}",
                             family="choice-22", note=reason, locator=f"fixture:{cell}:{mid}"))
    return {"source": {"stage": "fixture", "revision": "none", "locator": "local sentinel"},
            "contrasts": list(reversed(rows))}


def expected_panel_ledger(doc):
    rows = {(r["cell"], f'{r["contrast"]}/{r["metric"]}'): r for r in doc["contrasts"]}
    widths = {"coverage": 8 * 1.12, "size": 13 * 1.12}
    return {"panels": [dict(id=f"{cell}/{label}",
                            axis={"x": dict(scale="linear", min=-.55, max=1.55, unit="metric slot"),
                                  "y": dict(scale="linear", min=-widths[label], max=widths[label],
                                            unit="percentage points")},
                            marks=[dict(id=mid, x=x,
                                        # Match the exact operation used to convert source fractions.
                                        y=None if y is None else y / 100 * 100,
                                        lo=None if lo is None else lo / 100 * 100,
                                        hi=None if hi is None else hi / 100 * 100,
                                        planned=19, eligible=19, attempted=19, used=0 if y is None else 19,
                                        events=None, unit="independent simulation block",
                                        series=mid.split("/")[0], slice=cell, layer="observed",
                                        display="missing" if y is None else "main",
                                        **{k: rows[cell, mid][k] for k in ("uncertainty", "method", "note")})
                                   for mid, x, y, lo, hi in marks])
                        for (cell, label), marks in EXPECTED.items()]}


class ChoiceTest(unittest.TestCase):
    def test_bad_join_and_stage(self):
        doc = fixture_input()
        with self.assertRaisesRegex(ValueError, "Only production"):
            choice.load(doc)
        cases = [([*doc["contrasts"], doc["contrasts"][0]], "duplicate"),
                 (doc["contrasts"][:-1], "Missing contrasts")]
        for rows, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                choice.load({**doc, "contrasts": rows}, True)
        broken = copy.deepcopy(doc)
        broken["contrasts"][0]["family"] = "wrong"
        with self.assertRaisesRegex(ValueError, "Wrong-family"):
            choice.load(broken, True)
        broken = copy.deepcopy(doc)
        broken["contrasts"][0].update(lo=0, hi=0)
        with self.assertRaisesRegex(ValueError, "degenerate"):
            choice.load(broken, True)

    def test_plot_and_audit(self):
        doc = fixture_input()
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            input_ = out / "input.json"
            expected = out / "expected.json"
            input_.write_text(json.dumps(doc))
            expected.write_text(json.dumps(expected_panel_ledger(doc)))
            subprocess.run([sys.executable, str(HERE / "choice.py"), str(input_), str(out), "--fixture"],
                           check=True)
            with pymupdf.open(out / "choice-contrasts.pdf") as pdf:
                page = pdf[0]
                self.assertEqual(page.rect.width, 396)
                self.assertIn("TEST FIXTURE", page.get_text())
                self.assertIn("Matched score laws", page.get_text())
                spans = [s for b in page.get_text("dict")["blocks"] if b["type"] == 0
                         for line in b["lines"] for s in line["spans"] if s["text"].strip()]
                self.assertGreaterEqual(min(s["size"] for s in spans), 9.19)
                self.assertTrue(all(page.rect.contains(pymupdf.Rect(s["bbox"])) for s in spans))
            if AUDIT.exists():
                process = subprocess.run([sys.executable, str(AUDIT), str(expected),
                                          str(out / "choice-panels-observed.json")],
                                         check=True, capture_output=True, text=True)
                self.assertEqual(json.loads(process.stdout)["marks_compared"], 12)
            else:
                # Compare decoded coordinates even outside the agent skill installation.
                observed = json.loads((out / "choice-panels-observed.json").read_text())
                observed = {p["id"]: {m["id"]: m for m in p["marks"]} for p in observed["panels"]}
                for p in expected_panel_ledger(doc)["panels"]:
                    self.assertEqual(observed[p["id"]].keys(), {m["id"] for m in p["marks"]})
                    for m in p["marks"]:
                        self.assertEqual({k: observed[p["id"]][m["id"]][k] for k in m}, m)


if __name__ == "__main__":
    unittest.main()
