#!/usr/bin/env python3
"""Headline-cell sensitivity to the family heuristic (see family_sensitivity.py): the same targets and sources are scored
under (a) the grid's heuristic (organisation + first name token; results_raw) and (b) organisation-only blocking
(results_fs_org).  Both on the benchmarks that have model names (12 of 13; legalbench has none), family-blocked interpolation,
S = all, k in {10, 50}.  Output: results/sensitivity/family_org/headline_by_heuristic.csv
usage: family_sensitivity_agg.py --raw_default DIR --raw_org DIR --out DIR [--B 2000]
"""
import argparse, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate as AG
from bpred import analysis as A, data

ap = argparse.ArgumentParser()
ap.add_argument("--raw_default", default="/hutian/results_raw")
ap.add_argument("--raw_org", default="/hutian/results_fs_org")
ap.add_argument("--out", default="results/sensitivity/family_org")
ap.add_argument("--B", type=int, default=2000)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
METHODS = ["SRS", "SRS_CAL_ISO", "SRS_DIFF", "SADE", "BESTK", "KNN_PLAIN", "TINY_GP", "AP"]
benches = [b for b in data.ALL if os.path.isdir(os.path.join(a.raw_org, b))]
groups = {}
for b in benches:
    groups.setdefault(data.GROUP[b], []).append(b)
rows = []
for heur, raw in (("org+first_token (grid)", a.raw_default), ("organisation only", a.raw_org)):
    for g, bl in groups.items():
        cl = {b: A.Cells(b, "interp", "all", raw=raw) for b in bl}
        fu = sorted({f for c in cl.values() for f in c.fams()})
        fi = {f: i for i, f in enumerate(fu)}
        C = A.fam_counts(fu, a.B, seed=AG.sd(g, "fs", heur))
        sg = {b: AG.bench_stats(c, METHODS, [10, 50], C, fi, full_rank_ks=(10, 50))[0] for b, c in cl.items()}
        nt = int(sum(sum(c.n_targets()) for c in cl.values()))
        def put(lvl, name, k, m, met, arr):
            lo, hi = AG.ci(arr)
            rows.append(dict(heuristic=heur, level=lvl, benchmark_or_group=name, group=g, k=k, method=m, metric=met, value=float(arr[0]),
                             ci_lo=lo, ci_hi=hi, n_families=len(fu), n_benchmarks=len(bl), n_targets=nt, n_boot=a.B))
        for k in (10, 50):
            for m in METHODS:
                for met in ("ESS_RATIO", "MAE", "TAU"):
                    ds = [sg[b].get((m, k)) for b in bl]
                    if any(d is None or met not in d for d in ds):
                        continue
                    arr = np.array([d[met] for d in ds])
                    arr = np.exp(np.mean(np.log(arr), 0)) if met == "ESS_RATIO" else arr.mean(0)
                    put("group", g, k, m, met, arr)
                    for b in bl:
                        put("benchmark", b, k, m, met, sg[b][(m, k)][met])
            for m in ("SADE", "BESTK", "SRS_DIFF"):
                for met in ("LOGESS", "MAE", "TAU"):
                    per = []
                    for b in bl:
                        dm, ds_ = sg[b].get((m, k)), sg[b].get(("SRS", k))
                        if dm is None or ds_ is None or AG.mval(dm, met) is None or AG.mval(ds_, met) is None:
                            break
                        per.append(AG.mval(dm, met) - AG.mval(ds_, met))
                    if len(per) == len(bl):
                        put("group", g, k, f"{m}_minus_SRS", met, np.mean(per, 0))
df = pd.DataFrame(rows)
df.insert(0, "status", "final")
df.to_csv(os.path.join(a.out, "headline_by_heuristic.csv"), index=False)
print(len(df))
