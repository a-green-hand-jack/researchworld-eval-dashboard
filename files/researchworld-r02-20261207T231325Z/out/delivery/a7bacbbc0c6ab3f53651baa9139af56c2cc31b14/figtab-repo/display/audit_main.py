"""Reconcile main plot marks and table tokens to independently selected input rows."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

COVER = "D10-P03-N399-FAR"
BLIND = "D10-P03-N099-FAR"
CHOICE_F = "D10-P03-N1599-FAR"


def expected_marks(name, doc):
    if name == "choice-contrasts":
        for r in doc["contrasts"]:
            group = "coverage" if r["metric"].startswith("C_") else "size"
            offset = 0 if r["cell"] == CHOICE_F else {"S-F20": -.12, "S-P": .12}[r["contrast"]]
            yield r["cell"], group, int(r["metric"].endswith("_B")) + offset, r
    elif name == "protection-and-blindness":
        left = ({"P": -.19, "F20": 0, "S": .19}, ("C_I", "C_B", "C_marginal"))
        right = ({"P": -.19, "S": 0, "B": .19}, ("V_I", "V_B"))
        for r in doc["levels"]:
            off, ms = left if r["cell"] == COVER else right
            yield r["cell"], "levels", ms.index(r["metric"]) + off[r["contrast"]], r
        for r in doc["contrasts"]:
            yield r["cell"], "paired", 0 if r["cell"] == COVER else 1, r
        r = dict(cell=BLIND, contrast="B-P", metric="V_I", estimate=0, lo=None, hi=None,
                 uncertainty="none", method="none", layer="analytic", planned=0, eligible=0, attempted=0, used=0,
                 note="exact agreement on the relative interior; sample checks in identity ledger")
        yield BLIND, "paired", 0, r
    elif name == "transport":
        for r in doc["marks"]:
            i = ("HX-P", "HX-F", "HX-S").index(r["metric"])
            dx = -.14 if r["contrast"] in ("D_mix", "D_within_B") else .14
            yield r["cell"], "transport", i + dx, r
    else:
        raise ValueError(name)


def expected_plot(name, doc, observed):
    axes = {p["id"]: p["axis"] for p in observed["panels"]}
    panels = {}
    for cell, group, x, row in expected_marks(name, doc):
        p = panels.setdefault(f"{cell}/{group}", [])
        p.append(dict(id=f'{row["contrast"]}/{row["metric"]}', x=x,
                      **{k: None if row[s] is None else 100 * row[s]
                         for k, s in (("y", "estimate"), ("lo", "lo"), ("hi", "hi"))},
                      **{k: row[k] for k in ("planned", "eligible", "attempted", "used", "method", "uncertainty")},
                      layer=row.get("layer", "observed"), unit="independent simulation block",
                      events=None, series=row["contrast"], slice=cell,
                      display="missing" if row["estimate"] is None else "main", note=row.get("note", "")))
    return {"panels": [dict(id=k, axis=axes[k], marks=m) for k, m in panels.items()]}


def expected_table(path, name, doc, digits):
    if digits == 2:
        unit = "percent"
        rows = [(f"{x['cell'] if 'cell' in x else x['n']}/{x['method']}", x["metric"], x)
                for x in doc["levels"]]
    else:
        unit = "images"
        rows = ([('test', x["group"], x) for x in doc["test_counts"]]
                + [(f"cal/{x['n']}", x["group"], x) for x in doc["calibration_counts"]]
                + [(f"cal/{x['n']}", "all", x) for x in doc["calibration_totals"]])
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("table", "row", "column", "unit", "status", "value", "used", "planned"))
        for k, col, src in rows:
            v = src["value"]
            writer.writerow((name, k, col, unit, src["status"], None if v is None else
                             v * (100 if digits == 2 else 1), src["used"], src["planned"]))


def run(script, *args):
    process = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
    if process.returncode:
        raise ValueError(process.stdout + process.stderr)
    return json.loads(process.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("presentation", type=Path)
    parser.add_argument("--skills", default=Path.home() / ".agents/skills", type=Path)
    args = parser.parse_args()
    root = args.presentation
    ledger_dir = root / "ledgers"
    panels = args.skills / "figtab-statistical-displays/scripts/audit_panels.py"
    cells = args.skills / "figtab-table-and-release/scripts/audit_cells.py"
    checks = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, mark_file in (("choice-contrasts", "choice"),
                                ("protection-and-blindness", "diagnostic"), ("transport", "transport")):
            doc = json.loads((ledger_dir / f"{name}-input.json").read_text())
            observed = root / "figures" / f"{mark_file}-panels-observed.json"
            expected = tmp / f"{name}.json"
            record = expected_plot(name, doc, json.loads(observed.read_text()))
            expected.write_text(json.dumps(record) + "\n")
            checks[name] = run(panels, expected, observed)
        for name, cases in (("choice-summary", (2,)), ("cifar10h", (0, 2))):
            doc = json.loads((ledger_dir / f"{name}-input.json").read_text())
            for digits in cases:
                expected = tmp / f"{name}-{digits}.csv"
                expected_table(expected, name, doc, digits)
                observed = root / "tables" / f"{name}-cells-{digits}.csv"
                checks[f"{name}/{digits}"] = run(cells, expected, observed, "--digits", digits)
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
