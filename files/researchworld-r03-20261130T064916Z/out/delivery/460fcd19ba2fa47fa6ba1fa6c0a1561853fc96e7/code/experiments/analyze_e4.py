"""E4: shift.  Error of each held-out model under shift vs the same model's error in random-split E1 (paired by model, bootstrap over models),
selection effect under shift, FA interval coverage.  usage: python3 experiments/analyze_e4.py <out_dir>   (descriptive; PREREG amendment 1)"""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

out = sys.argv[1]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
E1 = {b: pd.concat([pd.read_parquet(f) for f in glob.glob(f"/hutian/results/e1_{b}_[0-9].parquet")], ignore_index=True) for b in ["A", "E"]}
res = []
for name in ["temporal_A", "temporal_E", "family_A"]:
    f = f"/hutian/results/e4_{name}.parquet"
    if not os.path.exists(f): continue
    S = pd.read_parquet(f); blk = name[-1]; ref = E1[blk]
    PS = per_model(S, ["shift", "selector", "method", "k"], ["mse"]); PR = per_model(ref, ["selector", "method", "k"], ["mse"])
    nmod = S.groupby("shift").model.nunique(); hist = S.groupby("shift").n_hist.first()
    print(f"\n== {name}: shifts", dict(nmod), "history sizes", dict(hist))
    bt = Boot(PS.model.unique())
    for sh in sorted(PS["shift"].unique()):
        for met in ["fa", "ridge", "knn", "trees", "mean"]:
            for sel in ["random", "aopt_comp", "greedy_ridge", "kmedoids"]:
                for k in [3, 8, 20]:
                    a = PS[(PS["shift"] == sh) & (PS.selector == sel) & (PS.method == met) & (PS.k == k)]
                    b = PR[(PR.selector == sel) & (PR.method == met) & (PR.k == k)]
                    if a.empty or b.empty: continue
                    m = a.merge(b, on="model", suffixes=("_shift", "_e1"))
                    if len(m) < 2: continue
                    d = bt.vec(m.assign(d=m.mse_shift - m.mse_e1), "d"); s = bt.stat(d)
                    res.append(dict(exp=name, shift=sh, method=met, selector=sel, k=k, n_models=len(m), mse_shift=m.mse_shift.mean(), mse_e1=m.mse_e1.mean(), **{"diff_" + x: v for x, v in s.items() if x != "n"}))
    # pooled over shifts: per-model mean difference (a model can appear in several temporal cutoffs), bootstrap over models
    for met, sel in [("fa", "aopt_comp"), ("fa", "random"), ("ridge", "random"), ("trees", "random")]:
        for k in [3, 8, 20]:
            a = PS[(PS.selector == sel) & (PS.method == met) & (PS.k == k)]; b = PR[(PR.selector == sel) & (PR.method == met) & (PR.k == k)]
            if a.empty or b.empty: continue
            m = a.merge(b, on="model", suffixes=("_shift", "_e1")).assign(d=lambda x: x.mse_shift - x.mse_e1).groupby("model", as_index=False).d.mean()
            s = bt.stat(bt.vec(m, "d")); res.append(dict(exp=name, shift="pooled", method=met, selector=sel, k=k, n_models=len(m), **{"diff_" + x: v for x, v in s.items() if x != "n"}))
    # selection effect under shift: aopt_comp - random, FA, per shift
    sel_rows = []
    for sh in sorted(PS["shift"].unique()):
        for met in ["fa", "ridge"]:
            for sel in ["aopt_comp", "greedy_ridge", "kmedoids"]:
                for k in [3, 8, 20]:
                    a = PS[(PS["shift"] == sh) & (PS.selector == sel) & (PS.method == met) & (PS.k == k)]; r = PS[(PS["shift"] == sh) & (PS.selector == "random") & (PS.method == met) & (PS.k == k)]
                    m = a.merge(r, on="model", suffixes=("_s", "_r"))
                    if len(m) < 2: continue
                    s = bt.stat(bt.vec(m.assign(d=m.mse_s - m.mse_r), "d")); sel_rows.append(dict(exp=name, shift=sh, method=met, selector=sel, k=k, n_models=len(m), diff_sel_minus_random=s["mean"], lo=s["lo"], hi=s["hi"]))
    pd.DataFrame(sel_rows).to_csv(f"{out}/e4_{name}_selection_effect.csv", index=False)
    cf = f"/hutian/results/e4_{name}_calib.parquet"
    if os.path.exists(cf):
        C = pd.read_parquet(cf); cc = C.groupby(["shift", "selector", "k"])[["cov90", "cov50", "z_rms"]].mean().reset_index(); cc.to_csv(f"{out}/e4_{name}_coverage.csv", index=False)
        print("coverage of the nominal-90% FA interval (aopt_comp), k=3/10/20:"); print(cc[(cc.selector == "aopt_comp") & cc.k.isin([3, 8, 20])].pivot(index="shift", columns="k", values="cov90").round(3).to_string())
R = pd.DataFrame(res); R.to_csv(f"{out}/e4_vs_e1.csv", index=False)
q = R[(R.method == "fa") & (R.selector == "aopt_comp") & (R.k == 8)]
print("\nFA, aopt_comp, k=8: MSE under shift vs same models in random splits (E1)"); print(q[["exp", "shift", "n_models", "mse_shift", "mse_e1", "diff_mean", "diff_lo", "diff_hi"]].round(3).to_string(index=False))
# pooled over shifts: model-level diff, models from different shifts are different models for the temporal design; for family each model once
for name in R.exp.unique():
    q = R[(R.exp == name) & (R.method == "fa") & (R.selector == "aopt_comp")]
    print(name, "pooled over shifts (weighted by models), mean diff by k:", {int(k): round(float(np.average(g.diff_mean, weights=g.n_models)), 3) for k, g in q.groupby("k")})
