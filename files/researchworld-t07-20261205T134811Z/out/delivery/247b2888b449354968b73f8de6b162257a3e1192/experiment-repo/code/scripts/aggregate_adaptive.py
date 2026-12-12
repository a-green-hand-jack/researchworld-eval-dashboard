"""Appendix table A3: collects results/adaptive_raw/<bench>.pkl (adaptive_reference.py) into results/adaptive_reference.csv.
Per (benchmark, regime, n/N) rows as computed, plus pooled rows (benchmark == "POOLED:<role>") with the Hartung-Knapp interval of the
log MAE ratio over the benchmarks of a role (confirm / dev), for `adaptive / random-mean` and for the frozen `ours / random-mean`.
python3 code/scripts/aggregate_adaptive.py [--raw results/adaptive_raw] [--out results/adaptive_reference.csv]"""
import argparse, glob, os, pickle, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import pool as P
from fewitems.data import DEV, CONFIRM

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="results/adaptive_raw"); ap.add_argument("--out", default="results/adaptive_reference.csv")
a = ap.parse_args()
rows = [r for f in sorted(glob.glob(f"{a.raw}/*.pkl")) for r in pickle.load(open(f, "rb"))]
d = pd.DataFrame(rows)
d["role"] = d.benchmark.map({**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}})
assert not d.role.isna().any() and not d.duplicated(["benchmark", "regime", "n_over_N"]).any()
assert (d.mae_adaptive.between(0, 1)).all() and (d.n_queries == d.n).all()
print(d.groupby("role").benchmark.nunique().to_dict(), "benchmarks;", "missing:", sorted(set(DEV + CONFIRM) - set(d.benchmark)))
out = [d.assign(kind="per_benchmark")]
for (role, reg, f), g in d.groupby(["role", "regime", "n_over_N"]):
    for pred in ("adaptive", "ours"):
        h = g.rename(columns={f"lr_{pred}": "est", f"lr_{pred}_se": "se"})
        r = P.pool_rows(h, "est", "se")
        out.append(pd.DataFrame([dict(benchmark=f"POOLED:{role}", regime=reg, n_over_N=f, role=role, kind=f"pooled_{pred}_vs_random_mean", lr_pooled=r["estimate"],
                                      lr_lo=r["lo"], lr_hi=r["hi"], tau2=r["tau2"], k_benchmarks=r["k_benchmarks"], n_families=r["n_eff_targets"])]))
pd.concat(out, ignore_index=True).to_csv(a.out, index=False)
print(pd.concat(out[1:]).query("role=='confirm'").round(3).to_string())
