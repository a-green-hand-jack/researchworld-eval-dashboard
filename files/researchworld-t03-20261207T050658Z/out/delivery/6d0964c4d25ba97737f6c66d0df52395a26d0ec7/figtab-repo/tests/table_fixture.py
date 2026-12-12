#!/usr/bin/env python3
"""Development table test with unequal sentinels and typed missing cells."""
import csv
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = {
    "id": "fixture",
    "columns": [dict(label="Control", align="l"), dict(label="Contrast [CI]", align="r"),
                dict(label="Wall (ms)", align="r"), dict(label="Completed", align="r")],
    "header_groups": [dict(label="", span=1), dict(label="Outcome", span=1), dict(label="Effort", span=2)],
    "fields": {"d": dict(unit="pp", digits=1), "lo": dict(unit="pp", digits=1), "hi": dict(unit="pp", digits=1),
               "wall": dict(unit="ms", digits=1), "n": dict(unit="case", digits=0)},
    "rows": [dict(id="alpha", group="first", cells=["A & B", "{d} [{lo}, {hi}]", "{wall}", "{n}"]),
             dict(id="beta", group="second", cells=["C", {"format": "{d} [{lo}, {hi}]", "collapse_missing": True},
                                                     "{wall}", "{n}"]),
             dict(id="gamma", group="second", cells=["D", "{d} [{lo}, {hi}]", "{wall}", "{n}"])],
}
SOURCE = """table,row,column,unit,status,value,used,planned
fixture,alpha,d,pp,observed,-2.406,14,20
fixture,alpha,lo,pp,observed,-6.043,14,20
fixture,alpha,hi,pp,observed,0.771,14,20
fixture,alpha,wall,ms,observed,8.427,14,20
fixture,alpha,n,case,observed,14,20,20
fixture,beta,d,pp,undefined,,0,20
fixture,beta,lo,pp,undefined,,0,20
fixture,beta,hi,pp,undefined,,0,20
fixture,beta,wall,ms,not_attempted,,0,20
fixture,beta,n,case,observed,0,20,20
fixture,gamma,d,pp,observed,-0.013,9,20
fixture,gamma,lo,pp,observed,-5.24,9,20
fixture,gamma,hi,pp,observed,3.451,9,20
fixture,gamma,wall,ms,censored,,0,20
fixture,gamma,n,case,observed,9,20,20
"""


def main(path):
    path.mkdir(parents=True, exist_ok=True)
    spec, data, tex = [path / name for name in ("layout.json", "source.csv", "fixture_only.tex")]
    spec.write_text(json.dumps(LAYOUT), encoding="utf-8")
    data.write_text(SOURCE, encoding="utf-8")
    command = [sys.executable, str(ROOT / "scripts/keyed_table.py"), str(spec), str(data), str(tex), str(path)]
    subprocess.run(command, check=True)
    found = tex.read_text(encoding="utf-8")
    for line in (r"\cmidrule(lr){3-4}", r"A \& B & $-2.4$ [$-6.0$, $0.8$] & $8.4$ & $14$",
                 r"C & -- & No run & $0$", r"D & $(-0.1,0)$ [$-5.2$, $3.5$] & Cens. & $9$"):
        if line not in found:
            raise AssertionError(f"expected formatted token(s) absent: {line}")
    reader = csv.DictReader(SOURCE.splitlines())
    rows = list(reader)
    for digits in (0, 1):
        with (path / f"expected-{digits}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(row for row in rows if (row["unit"] == "case") == (digits == 0))
    data.write_text(SOURCE.replace("alpha,wall,ms,observed", "alpha,wall,pp,observed"), encoding="utf-8")
    bad = subprocess.run(command, capture_output=True, text=True)
    if bad.returncode == 0 or "inconsistent unit" not in bad.stderr:
        raise AssertionError("table accepted incompatible units")
    data.write_text(SOURCE, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
