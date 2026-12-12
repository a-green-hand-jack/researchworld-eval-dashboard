#!/usr/bin/env python3
"""Non-study schema/geometry fixture; its matrices are not results."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pyarrow as pa
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
FAMILIES = [("GC", "LR"), ("GC", "GBT"), ("ACS", "LR"), ("ACS", "GBT"), ("ACS", "MLP"),
            ("PD", "LR"), ("PD", "GBT"), ("PD", "MLP")]


def fp(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ep(value, lo=None, hi=None, unidentified=False, undefined=False):
    a, b = (.35, .61) if unidentified else (value, value)
    return dict(estimate=value, estimate_lo=a, estimate_hi=b, lo=lo, hi=hi, interval="test interval",
                undefined=undefined, bounded=unidentified, n=2, degenerate=False)


def fixture():
    tasks, roster, one, rates, agreement, setup, gap, scored = [], [], [], [], [], [], [], []
    for i, (d, m) in enumerate(FAMILIES):
        groups = [f"{i}-grp-{j}" for j in range(2)]
        tasks.append(dict(dataset=d, model=m, cases=[dict(group_id=g, record_id=g + "-row") for g in groups]))
        selector = dict(dataset=d, model=m, method="KERNEL")
        setup.append(dict(dataset=d, model=m, oracle="analytic" if m == "LR" else "enum", n=2,
                          oracle_known=1 if i == 5 else 2, p=10+i, encoded_p=20+i,
                          auc=None if i == 7 else .502 + i/40))
        if m != "LR":
            gap.append(dict(**selector, cap=128, strata=[], decision="unresolved"))
            scored.extend(dict(**selector, cap=128, case=g, repeat=r,
                               rho=None if j == 0 and r == 0 else i / 1000,
                               error=None if j == 0 and r < 2 else 0.001 if r == 1 else i * r / 10,
                               mismatch=None if j == 0 and r < 2 else r != 1,
                               outcome="fixture outcome", stratum="fragile", radius_limit="rank gap",
                               tied=False, scale_floored=False)
                          for j, g in enumerate(groups) for r in range(3))
        for cap in (64, 128, 512):
            roster.extend(dict(panel=f"test_{d}_{m}", case=g, disposition="run", method="KERNEL", config=f"Q{cap:03}",
                               seed=f"{g}-{cap}-{r}") for g in groups for r in range(3))
            bounds = ep(None, .12, .91, unidentified=True)
            j = ep(.30 + .08 * i, .05, .99) if (i, cap) != (5, 128) else bounds
            s = dict(eligible=2, scheduled=6, attempted=6, valid=5 if i == 5 else 6,
                     known_groups=1 if i == 5 else 2, valid_known=3 if i == 5 else 6,
                     unknown_valid=2 if i == 5 else 0, saturated=0)
            rates.append(dict(**selector, cap=cap, joint=j, signed=ep(.63), vector=ep(.92), support=s))
            if cap == 128:
                joint = bounds if i == 5 else ep(.5, .009, .991)
                one.append(dict(**selector, cap=cap, decision="unresolved", joint=joint, **{"pass": 1}))
                if m != "LR":
                    q = ep(0, .0, .7) if i == 7 else ep(.5, .01, .99)
                    agree_groups = 0 if i == 7 else 2
                    risk = ep(None, undefined=True) if i == 7 else ep(.25, .01, .99)
                    agreement.append(dict(**selector, cap=cap, decision="unresolved", q=q, w=q, w_given_q=risk,
                                          joint_given_q=risk, ungated_signed=ep(.31, .01, .99), ungated_joint=ep(.45, .02, .97),
                                          pair_total=6, pair_valid=6, pair_agree=agree_groups, pair_unknown=0, agree_groups=agree_groups,
                                          anchor=dict(agree=int(bool(agree_groups)), wrong=0, unknown=0, decision="unresolved",
                                                      risk=ep(0, .0, .99) if agree_groups else ep(None, undefined=True)), support=s))
    identity = dict(tasks=tasks, caps=[64, 128, 512], repeat=3, roster_sha256=fp(roster))
    return (dict(fingerprint=fp(identity), identity=identity),
            dict(fingerprint=fp(identity), cells=roster),
            dict(fingerprint=fp(identity), one=one, rates=rates, agreement=agreement, setup=setup, gap=gap)), scored


def main(base):
    run, out = base / "fixture-inputs", base / "fixture-outputs"
    (run / "results").mkdir(parents=True, exist_ok=True)
    inputs, scored = fixture()
    for path, content in zip(("lock.json", "expected.json", "results/summary.json"), inputs):
        (run / path).write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    args = [sys.executable, str(ROOT / "scripts/heldout_displays.py"), str(run), str(out)]
    subprocess.run(args, check=True)
    f1 = json.loads((out / "provenance/one_shot-observed.json").read_text())
    expected_id = "PD/LR/primary"
    intervals = [m for p in f1["panels"] for m in p["marks"] if m["id"] == expected_id]
    assert len(intervals) == 1 and intervals[0]["glyph"].startswith("interval only")
    assert intervals[0]["identification"] == [.35, .61] and intervals[0]["lo"] == .12
    f2 = json.loads((out / "provenance/agreement-observed.json").read_text())
    missing = [m for p in f2["panels"] for m in p["marks"] if m["y"] is None]
    assert len(missing) == 3 and all(m["used"] == 0 for m in missing)
    pq.write_table(pa.Table.from_pylist(scored), run / "results" / "trials_scored.parquet")
    for script in ("setup_table.py", "radius_plot.py"):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script), str(run), str(out)], check=True)
    assert "& $18$" not in (out / "panel_reference.tex").read_text()
    assert "& $16$ & $26$ & $0.652$" in (out / "panel_reference.tex").read_text()
    margin = json.loads((out / "provenance" / "radius-support.json").read_text())
    assert len(margin["without_coordinates"]) == 10
    assert all(k["numeric_coordinates"] == 4 for k in margin["support_by_cell"].values())
    expected = run / "expected.json"
    original = expected.read_text()
    altered = json.loads(original)
    altered["cells"][0]["disposition"] = "not_attempted"
    expected.write_text(json.dumps(altered), encoding="utf-8")
    failed = subprocess.run(args, capture_output=True, text=True)
    assert failed.returncode > 0 and "terminal ledger digest" in failed.stderr
    expected.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
