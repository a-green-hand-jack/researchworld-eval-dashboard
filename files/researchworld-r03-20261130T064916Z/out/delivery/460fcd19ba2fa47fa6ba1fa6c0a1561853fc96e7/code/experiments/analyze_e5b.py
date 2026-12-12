"""E5b: (i) rank sweep for FA (fixed ranks, argmax-likelihood rank `fa`, task-CV rank `fa_tcv`) vs ridge; (ii) history size M_h.  usage: python3 experiments/analyze_e5b.py <out_dir>"""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *
out = sys.argv[1]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
R = "/hutian/results"
rd = lambda pat: pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{R}/{pat}"))], ignore_index=True)

D = rd("e5b_rank_[0-9].parquet"); print("RANK sweep: splits", D.split.nunique(), "models", D.model.nunique())
P = per_model(D, ["selector", "method", "k"], ["mse"]); bt = Boot(P.model.unique())
tab = P.groupby(["selector", "method", "k"]).mse.mean().unstack("k"); tab.to_csv(f"{out}/e5b_rank_mse.csv")
for sel in ["aopt_comp", "random", "greedy_ridge"]:
    print(f"\n{sel}: mean MSE"); print(tab.loc[sel].round(3).to_string())
rows = []
for sel in ["aopt_comp", "random", "greedy_ridge"]:
    for k in sorted(P.k.unique()):
        for ref, o in [("fa", "fa_tcv"), ("fa", "ridge"), ("fa_tcv", "ridge")]:
            a = P[(P.selector == sel) & (P.method == ref) & (P.k == k)]; b = P[(P.selector == sel) & (P.method == o) & (P.k == k)]
            m = a.merge(b, on="model", suffixes=("_r", "_o")); s = bt.stat(bt.vec(m.assign(d=m.mse_o - m.mse_r), "d"))
            rows.append(dict(selector=sel, k=k, ref=ref, other=o, mse_ref=m.mse_r.mean(), mse_other=m.mse_o.mean(), diff=s["mean"], lo=s["lo"], hi=s["hi"], p=s["p"]))
T = pd.DataFrame(rows); T["p_holm"] = holm(T.p.values)[1]; T.to_csv(f"{out}/e5b_rank_paired.csv", index=False)
print("\npaired (mse_other - mse_ref; >0 means ref better):"); print(T[T.selector == "aopt_comp"].round(3).to_string(index=False))
# best fixed rank per k (oracle rank, chosen on the test models = optimistic bound) vs the history-only rules
fx = tab.loc["aopt_comp"].loc[[m for m in tab.loc["aopt_comp"].index if m.startswith("fa_r")]]
print("\nbest fixed rank per k (aopt_comp; test-selected, optimistic):", {int(k): (fx[k].idxmin(), round(fx[k].min(), 3)) for k in fx.columns})

# (ii) history size M_h (random subsample of the E1 history; M_h = full history is E1 itself, see analyze_e1.py)
import warnings; warnings.filterwarnings("ignore")
fs = sorted(glob.glob(f"{R}/e5b_hist_[0-9].parquet"))
if fs:
    H = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    H = H.drop_duplicates(["split", "hist", "selector", "method", "k", "model"])
    print("\nHIST sweep: splits", H.split.nunique(), "models", H.model.nunique())
    PH = per_model(H, ["hist", "selector", "method", "k"], ["mse"]); bh = Boot(PH.model.unique())
    th = PH.groupby(["hist", "selector", "method", "k"]).mse.mean().unstack("k"); th.to_csv(f"{out}/e5b_hist_mse.csv")
    rows = []
    for mh in sorted(PH["hist"].unique()):
        for k in sorted(PH.k.unique()):
            def g(s, m): return PH[(PH["hist"] == mh) & (PH.selector == s) & (PH.method == m) & (PH.k == k)]
            for name, a, b in [("aopt_comp vs random (FA)", g("aopt_comp", "fa"), g("random", "fa")),
                               ("greedy_ridge vs random (FA)", g("greedy_ridge", "fa"), g("random", "fa")),
                               ("kmedoids vs random (FA)", g("kmedoids", "fa"), g("random", "fa")),
                               ("FA vs ridge (aopt_comp)", g("aopt_comp", "fa"), g("aopt_comp", "ridge"))]:
                m = a.merge(b, on="model", suffixes=("_a", "_b")); s = bh.stat(bh.vec(m.assign(d=m.mse_a - m.mse_b), "d"))
                rows.append(dict(hist=mh, k=k, contrast=name, diff=s["mean"], lo=s["lo"], hi=s["hi"], p=s["p"], n_models=s["n"]))
    TH = pd.DataFrame(rows); TH["p_holm"] = holm(TH.p.values)[1]; TH.to_csv(f"{out}/e5b_hist_paired.csv", index=False)
    print(th.loc[:, :].round(3).to_string())
    print(TH[TH.contrast.str.startswith("aopt_comp")].round(3).to_string(index=False))
