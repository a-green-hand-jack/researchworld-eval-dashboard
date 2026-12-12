"""E6: second matrix kind (generative-LLM leaderboards).  usage: python3 experiments/analyze_e6.py <out_dir>
Per board: MSE by selector x method x k; FA vs mean/ridge/knn/trees (paired over held-out models, bootstrap); selector vs random (FA); best_subset as the brute-force reference."""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *
out = sys.argv[1]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
rows = []
for b in ["oll", "helm", "livebench"]:
    f = f"/hutian/results/e6_{b}.parquet"
    if not os.path.exists(f): continue
    D = pd.read_parquet(f); P = per_model(D, ["selector", "method", "k"], ["mse"]); bt = Boot(P.model.unique(), B=5000)
    N = {"oll": 6, "helm": 10, "livebench": 5}[b]
    tab = P.groupby(["selector", "method", "k"]).mse.mean().unstack("k"); tab.to_csv(f"{out}/e6_{b}_mse.csv")
    print(f"\n== {b}: N={N}, splits {D.split.nunique()}, models {P.model.nunique()}; selectors {sorted(D.selector.unique())}")
    print("mean MSE, method=fa:"); print(tab.xs("fa", level="method").round(3).to_string())
    print("mean MSE, selector=aopt_comp (or aopt):")
    s0 = "aopt_comp" if "aopt_comp" in tab.index.get_level_values(0) else "aopt"; print(tab.loc[s0].round(3).to_string())
    for k in sorted(P.k.unique()):
        if k >= N: continue
        for sel in [s0, "random"]:
            a = P[(P.selector == sel) & (P.method == "fa") & (P.k == k)]
            for o in ["mean", "ridge", "knn", "trees"]:
                c = P[(P.selector == sel) & (P.method == o) & (P.k == k)]
                m = a.merge(c, on="model", suffixes=("_r", "_o"))
                if len(m) < 2: continue
                s = bt.stat(bt.vec(m.assign(d=m.mse_o - m.mse_r), "d")); rows.append(dict(board=b, kind="method", selector=sel, k=k, ref="fa", other=o, mse_ref=m.mse_r.mean(), mse_other=m.mse_o.mean(), diff=s["mean"], lo=s["lo"], hi=s["hi"], p=s["p"]))
        for sel in sorted(set(D.selector) - {"random"}):
            a = P[(P.selector == sel) & (P.method == "fa") & (P.k == k)]; c = P[(P.selector == "random") & (P.method == "fa") & (P.k == k)]
            m = a.merge(c, on="model", suffixes=("_s", "_r"))
            if len(m) < 2: continue
            s = bt.stat(bt.vec(m.assign(d=m.mse_r - m.mse_s), "d")); rows.append(dict(board=b, kind="selector", selector=sel, k=k, ref="fa", other="random", mse_ref=m.mse_s.mean(), mse_other=m.mse_r.mean(), diff=s["mean"], lo=s["lo"], hi=s["hi"], p=s["p"]))
T = pd.DataFrame(rows)
for kind in ["method", "selector"]:
    q = T.kind == kind; T.loc[q, "p_holm"] = holm(T[q].p.values)[1]
T.to_csv(f"{out}/e6_paired.csv", index=False)
print("\nFA vs methods (diff = mse_other - mse_fa; >0 FA better):"); print(T[(T.kind == "method") & (T.selector.isin(["aopt_comp", "aopt"]))].round(3).to_string(index=False))
print("\nselector vs random with FA (diff = mse_random - mse_selector; >0 selector better):"); print(T[T.kind == "selector"].round(3).to_string(index=False))
