#!/usr/bin/env python3
"""Power statement from the SRS arm only (no method result is read).

For each (benchmark | group, split, S): number of target families, the effective number of independent target families
n_eff = (sum_f w_f)^2 / sum_f w_f^2 with w_f = target models of family f summed over the partitions (and over the group's
benchmarks at group level), the SRS ESS ratio and its family-bootstrap CI from `cells.csv` (it must contain 1: SRS is the
reference), and the smallest ESS ratio detectable with 80 % power by a two-sided 5 % interval on the log scale,

    MDE(c) = exp((1.96 + 0.84) * c / sqrt(n_eff)),   c = assumed between-family SD of the log (MSE_SRS / MSE_method) ratio.

c is a planning assumption (0.25, 0.5, 1.0), not a measurement; the realised standard error is in `cells.csv`/`decision.csv`.
The pre-registered rule needs the point estimate >= 1.25 as well, so the effective threshold is max(1.25, MDE(c)).
usage: power.py [--raw DIR] [--tidy DIR] [--out FILE] [--k 50]
"""
import argparse, os, sys, glob
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import analysis as A, data

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default=A.RAW)
ap.add_argument("--tidy", default="results/tidy")
ap.add_argument("--out", default="results/power.csv")
ap.add_argument("--k", type=int, default=50)
a = ap.parse_args()
cells = pd.read_csv(os.path.join(a.tidy, "cells.csv"))
srs = cells[(cells.method == "SRS") & (cells.metric == "ESS_RATIO") & (cells.k == a.k)]
Z = 1.96 + 0.84
rows = []
for split, S in sorted({(r.split, r.S) for r in srs.itertuples()}, key=str):
    fam_w = {}
    for b in sorted(srs[(srs.split == split) & (srs.S == S) & (srs.level == "benchmark")].benchmark.unique()):
        cl = A.Cells(b, split, str(S), raw=a.raw)
        w = {}
        for p in cl.parts:
            for f in p["z"]["fam_t"]:
                w[f] = w.get(f, 0) + 1
        fam_w[b] = w
    units = [(b, "benchmark", w) for b, w in fam_w.items()]
    for g in sorted({data.GROUP[b] for b in fam_w}):
        w = {}
        for b in fam_w:
            if data.GROUP[b] == g:
                for f, n in fam_w[b].items():
                    w[f] = w.get(f, 0) + n
        units.append((g, "group", w))
    for name, level, w in units:
        v = np.array(list(w.values()), float)
        n_eff = v.sum() ** 2 / (v ** 2).sum()
        r = srs[(srs.split == split) & (srs.S == S) & (srs.level == level) & (srs.benchmark == name)]
        if not len(r):
            continue
        r = r.iloc[0]
        row = dict(level=level, unit=name, split=split, S=S, k=a.k, n_targets=int(v.sum()), n_families=len(v), n_eff_families=round(n_eff, 1),
                   srs_ess_ratio=r.value, srs_ci_lo=r.ci_lo, srs_ci_hi=r.ci_hi, srs_ci_contains_1=int(r.ci_lo <= 1 <= r.ci_hi))
        for c in (0.25, 0.5, 1.0):
            row[f"mde_c{c}"] = float(np.exp(Z * c / np.sqrt(n_eff)))
        rows.append(row)
out = pd.DataFrame(rows)
out.to_csv(a.out, index=False)
pd.set_option("display.width", 250)
print(out[out.split.eq("interp") & out.S.eq("all")].round(3).to_string())
