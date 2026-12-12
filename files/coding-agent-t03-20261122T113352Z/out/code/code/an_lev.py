"""E4 (exploratory, post hoc addition): Leverage SHAP vs Kernel / Permutation SHAP.  Writes results/derived/e4_lev.csv, e4_summary.json.
Usage: python code/an_lev.py"""
import os, sys, pickle, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *
OUT = os.path.join(RES, "derived")
cells = pd.read_csv(os.path.join(OUT, "cells.csv")); inst = pickle.load(open(os.path.join(OUT, "inst.pkl"), "rb"))
C = [1, 2, 4, 8, 16, 32, 64]
def cl(e, ds, k, c):
    q = cells[(cells.exp == e) & (cells.ds == ds) & (cells.model == k) & (cells.c == c)]
    return q.iloc[0] if len(q) else None
rows = []
for ds in DATASETS:
    for k in MODELS:
        for vs in ["kern", "perm"]:
            cs = []
            for c in C:
                a, b = cl("lev", ds, k, c), cl(vs, ds, k, c)
                if a is None or b is None or a.exhaustive or b.exhaustive or a.frac_blowup > 0 or b.frac_blowup > 0:
                    continue
                cs.append(c)
            if not cs:
                continue
            d_o3 = np.mean([inst[("lev", ds, k, 0, c, "fixed", 100)]["O3"] - inst[(vs, ds, k, 0, c, "fixed", 100)]["O3"] for c in cs], axis=0)
            m, lo, hi = boot_ci(d_o3, seed=21)
            rec = dict(vs=vs, ds=ds, model=k, n_c=len(cs), diff=m, lo=lo, hi=hi)
            if all("relerr" in inst[("lev", ds, k, 0, c, "fixed", 100)] and "relerr" in inst[(vs, ds, k, 0, c, "fixed", 100)] for c in cs):
                lr = np.mean([np.log(inst[("lev", ds, k, 0, c, "fixed", 100)]["relerr"] / inst[(vs, ds, k, 0, c, "fixed", 100)]["relerr"]) for c in cs], axis=0)
                mm, l2, h2 = boot_ci(lr, seed=22)
                rec.update(logratio_relerr=mm, lr_lo=l2, lr_hi=h2)
            rows.append(rec)
t = pd.DataFrame(rows); t.to_csv(os.path.join(OUT, "e4_lev.csv"), index=False)
S = {}
for vs, nm in [("kern", "K"), ("perm", "P")]:
    g = t[t.vs == vs]
    if "lr_lo" in g:
        gg = g.dropna(subset=["lr_lo"])
        S[f"eFour{nm}ErrBetter"] = int((gg.lr_hi < 0).sum()); S[f"eFour{nm}ErrWorse"] = int((gg.lr_lo > 0).sum())
        S[f"eFour{nm}ErrRatioMed"] = f"{np.exp(gg.logratio_relerr.median()):.2f}"; S[f"eFour{nm}ErrN"] = len(gg)
        S[f"eFour{nm}ErrRatioLo"] = f"{np.exp(gg.logratio_relerr.min()):.2f}"; S[f"eFour{nm}ErrRatioHi"] = f"{np.exp(gg.logratio_relerr.max()):.2f}"
# equal-rows lev vs perm (log-rows interpolation, same as E1)
rows = []
for ds in DATASETS:
    for k in MODELS:
        cur = {}
        for e in ["lev", "perm"]:
            xs, ys = [], []
            for c in C:
                r = cl(e, ds, k, c)
                if r is None or r.exhaustive or r.frac_blowup > 0: continue
                xs.append(np.log10(r.rows_mean)); ys.append(inst[(e, ds, k, 0, c, "fixed", 100)]["O3"])
            if len(xs) >= 2: cur[e] = (np.array(xs), np.array(ys))
        if len(cur) < 2: continue
        lo = max(cur["lev"][0].min(), cur["perm"][0].min()); hi = min(cur["lev"][0].max(), cur["perm"][0].max())
        if hi <= lo: continue
        grid = np.linspace(lo, hi, 8); N = cur["lev"][1].shape[1]; idx = boot_idx(N, 500, seed=23)
        crv = lambda e, ii: np.interp(grid, cur[e][0], cur[e][1][:, ii].mean(1))
        d0 = (crv("lev", np.arange(N)) - crv("perm", np.arange(N))).mean()
        db = np.array([(crv("lev", ii) - crv("perm", ii)).mean() for ii in idx])
        rows.append(dict(ds=ds, model=k, diff=d0, lo=np.quantile(db, .025), hi=np.quantile(db, .975)))
tr = pd.DataFrame(rows); tr.to_csv(os.path.join(OUT, "e4_lev_vs_perm_equal_rows.csv"), index=False)
S["eFourRowsN"] = len(tr); S["eFourRowsLevBetter"] = int((tr.lo > 0).sum()); S["eFourRowsLevWorse"] = int((tr.hi < 0).sum())
S["eFourRowsDiffLo"] = f"{tr['diff'].min():.3f}"; S["eFourRowsDiffHi"] = f"{tr['diff'].max():.3f}"
# lev at c=1 (rank-deficient regression handled by min-norm lstsq)
k1 = cells[(cells.exp == "lev") & (cells.c == 1)]
S["levC1BlowN"] = int((k1.frac_blowup > 0).sum()); S["levC1N"] = len(k1)
json.dump(S, open(os.path.join(OUT, "e4_summary.json"), "w"), indent=1)
print(t.groupby("vs")[["diff"]].describe().round(3)); print(S)
