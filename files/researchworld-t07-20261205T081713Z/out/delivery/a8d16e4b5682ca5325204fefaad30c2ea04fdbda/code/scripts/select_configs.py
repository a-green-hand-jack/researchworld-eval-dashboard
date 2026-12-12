"""Apply the pre-specified selection rule (PROTOCOL.md) to the inner (source-only) tuning results.
Writes results/selected_n<n>.json: per benchmark primary / source-only / uniform configurations (argmin criterion)."""
import sys, json, glob, os
sys.path.insert(0, "src")
import numpy as np
from bpexp import configs, data
n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
TAG = "" if len(sys.argv) < 3 or sys.argv[2] == "extrapolation" else "_" + sys.argv[2]
sel = {}
for b in data.BENCHMARKS:
    f = f"results/inner/{b}{TAG}_n{n}.json"
    if not os.path.exists(f):
        continue
    d = json.load(open(f))
    rows = d["rows"]
    def best(pred):
        c = [r for r in rows if pred(r["cfg"])]
        return min(c, key=lambda r: (r["crit"], r["name"]))
    p, so, un = best(lambda c: True), best(configs.is_source_only), best(configs.is_uniform)
    sel[b] = dict(primary=p["cfg"], source_only=so["cfg"], uniform=un["cfg"],
                  crit=dict(primary=p["crit"], source_only=so["crit"], uniform=un["crit"],
                            random=[r["crit"] for r in rows if r["cfg"] == dict(pred="none", H=1, c=1.0)][0]),
                  inner=dict(R=d["R"], n_pseudo_targets=d["n_pseudo_targets"], inner_gap_acc=d["inner_gap_acc"]))
    print(b, "primary:", p["name"], round(p["crit"], 3), "| uniform:", un["name"], round(un["crit"], 3), "| source-only:", so["name"], round(so["crit"], 3))
json.dump(sel, open(f"results/selected_n{n}{TAG}.json", "w"), indent=1)
