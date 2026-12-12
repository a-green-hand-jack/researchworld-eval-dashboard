"""Check renderer tokens and provenance on asymmetric, fixture-only records."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tables
from appendix import interval
from joins import Result

AUDIT = Path.home() / ".agents/skills/figtab-table-and-release/scripts/audit_cells.py"
HERE = Path(__file__).resolve().parent
SRC = {"stage": "fixture", "revision": "none", "locator": "local sentinels"}


def row(value, denominator, **keys):
    status = "undefined" if value is None else "observed"
    return dict(value=value, status=status, used=denominator, planned=denominator,
                locator="fixture:" + "/".join(map(str, keys.values())),
                note="sentinel: no group" if value is None else "", **keys)


def choice_fixture():
    cells = ("D10-P03-N1599-FAR", "D10-P03-N1599-OVERLAP")
    methods = ("HX-P", "HX-F", "HX-S")
    metrics = ("C_I", "C_B", "V_I", "V_B")
    levels = [row((84 + c + m - k * 10) / 100, 12, cell=cell, method=method, metric=metric)
              for c, cell in enumerate(cells) for m, method in enumerate(methods)
              for k, metric in enumerate(metrics)]
    floors = [dict(cell=cell, method=m, state="descriptive" if c == 0 and m == "HX-P" else "eligible",
                   locator=f"fixture:{cell}/{m}/floor") for c, cell in enumerate(cells) for m in methods]
    decisions = [dict(cell=c, peer=p, state=d, locator=f"fixture:{c}/{p}/decision")
                 for c, p, d in [(cells[0], "HX-F", "match_unresolved"),
                                 (cells[1], "HX-F", "size_tradeoff"), (cells[1], "HX-P", "peer_smaller")]]
    return dict(source=SRC, levels=levels[::-1], floors=floors, decisions=decisions)


def real_fixture():
    sizes = [19, 37, 67, 101]
    methods = ("HX-P", "HX-F", "HX-S")
    groups = ("all", "k1", "k2-3", "k4+")
    ns = (113, 7, 0, 106)
    levels = [row(v, den, n=n, method=m, metric=metric)
              for n in sizes for m in methods
              for v, den, metric in zip((.906, .777, None, .939, .00002, .509),
                                        (*ns, 34, 34), (*groups, "V_I", "V_B"))]
    test_counts = [row(v, 113, group=g) for v, g in zip(ns, groups)]
    counts = [(1, 6, 12), (1, 10, 26), (2, 20, 45), (11, 24, 66)]
    cal_counts = [row(v, n, n=n, group=g) for n, triple in zip(sizes, counts)
                  for g, v in zip(groups[1:], triple)]
    totals = [row(n, n, n=n) for n in sizes]
    return dict(source=SRC, calibration_sizes=sizes, levels=levels, test_counts=test_counts,
                calibration_counts=cal_counts, calibration_totals=totals)


def expected_csv(path, name, source, digits):
    # Build the reference keys from input data, independently of table order and output text.
    if digits == 2:
        unit = "percent"
        rows = [(f"{x['cell'] if 'cell' in x else x['n']}/{x['method']}", x["metric"], x)
                for x in source["levels"]]
    else:
        unit = "images"
        rows = ([('test', x["group"], x) for x in source["test_counts"]]
                + [(f"cal/{x['n']}", x["group"], x) for x in source["calibration_counts"]]
                + [(f"cal/{x['n']}", "all", x) for x in source["calibration_totals"]])
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("table", "row", "column", "unit", "status", "value", "used", "planned"))
        for key, col, src in rows:
            v = src["value"]
            writer.writerow((name, key, col, unit, src["status"], None if v is None
                             else v * (100 if digits == 2 else 1), src["used"], src["planned"]))


class TablesTest(unittest.TestCase):
    def test_tokens_and_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            for name, fixture, tokens, places in [
                ("choice-summary", choice_fixture(), ["P & 84.00 & 74.00 & 64.00 & 54.00 & Descriptive",
                                                      "S vs. P: Comparable coverage; P preferred"], (2,)),
                ("cifar10h", real_fixture(), ["P & 90.60 & 77.70 & --- & 93.90 & $<0.01$ & 50.90",
                                             "Calibration $n=67$: 2, 20, 45", "(113)"], (0, 2)),
            ]:
                with self.subTest(table=name):
                    inp = out / f"{name}.json"
                    inp.write_text(json.dumps(fixture))
                    subprocess.run([sys.executable, str(HERE / "tables.py"), name, str(inp), str(out), "--fixture"],
                                   check=True)
                    pdf_body = (out / f"{name}.tex").read_text()
                    self.assertIn("TEST FIXTURE", pdf_body)
                    for token in tokens:
                        self.assertIn(token, pdf_body)
                    for digits in places:
                        target = out / f"{name}-expected-{digits}.csv"
                        expected_csv(target, name, fixture, digits)
                        if AUDIT.exists():
                            subprocess.run([sys.executable, str(AUDIT), str(target),
                                            str(out / f"{name}-cells-{digits}.csv"), "--digits", str(digits)],
                                           check=True, capture_output=True, text=True)

    def test_ci_bracket_is_not_tex_row_spacing(self):
        r = Result(dict(point="0.02", lower="-0.01", upper="0.03", n_used="8", n_expected="8",
                        reason="", status="ok", numerator="", denominator=""), "fixture:paired")
        printed = interval(tables.Cells("fixture"), "row", "contrast", r, "delta", stack=True)
        self.assertEqual(printed, r"\shortstack{2.00\\{[-1.00, 3.00]}}")

    def test_reject_invalid_partition_and_verdict(self):
        cd = choice_fixture()
        cd["floors"][-1]["state"] = "uncertain"
        with self.assertRaisesRegex(ValueError, "coverage floors"):
            tables.render_choice(cd)
        rd = real_fixture()
        rd["test_counts"][0]["value"] += 1
        with self.assertRaisesRegex(ValueError, "partition"):
            tables.render_real(rd)
        rd = real_fixture()
        rd["levels"][0]["planned"] += 1
        with self.assertRaisesRegex(ValueError, "denominator"):
            tables.render_real(rd)


if __name__ == "__main__":
    unittest.main()
