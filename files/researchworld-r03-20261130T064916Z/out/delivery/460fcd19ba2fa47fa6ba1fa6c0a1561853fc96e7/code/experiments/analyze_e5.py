"""E5 (H3: FA vs nonlinear / mixture / transformed) and E5b (rank, history-size ablations).  usage: python3 experiments/analyze_e5.py <out_dir>
Paired differences in per-model MSE (history-standardised units) with percentile bootstrap over held-out models; Holm over the printed family per table."""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

out = sys.argv[1]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
R = "/hutian/results"


def rd(pat):
    fs = sorted(glob.glob(f"{R}/{pat}")); return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else None


def compare(D, ref, others, sels, ks, tag, group=None):
    """mse(other) - mse(ref); positive = ref better.  one row per (selector,k,other)."""
    P = per_model(D, ["selector", "method", "k"], ["mse"]); bt = Boot(P.model.unique()); rows = []
    for sel in sels:
        for k in ks:
            a = P[(P.selector == sel) & (P.method == ref) & (P.k == k)]
            if a.empty: continue
            for o in others:
                b = P[(P.selector == sel) & (P.method == o) & (P.k == k)]
                m = a.merge(b, on="model", suffixes=("_ref", "_o"))
                if len(m) < 2: continue
                s = bt.stat(bt.vec(m.assign(d=m.mse_o - m.mse_ref), "d"))
                rows.append(dict(tag=tag, selector=sel, k=k, ref=ref, other=o, n_models=len(m), mse_ref=m.mse_ref.mean(), mse_other=m.mse_o.mean(), diff=s["mean"], lo=s["lo"], hi=s["hi"], p=s["p"]))
    T = pd.DataFrame(rows)
    if len(T): T["p_holm"] = holm(T.p.values)[1]
    return T


# ---- E5: FA vs logit/rank-normal transform, mfa
for name, others in [("logit", ["ridge", "knn", "trees"]), ("rank", ["ridge", "knn", "trees"]), ("mfa", ["ridge", "mfa"])]:
    D = rd(f"e5_{name}.parquet")
    if D is None: continue
    print(f"\n== E5 {name}: splits {D.split.nunique()}, methods {sorted(D.method.unique())}")
    # absolute error of each method, per selector at k in 3,8,20
    P = per_model(D, ["selector", "method", "k"], ["mse"]); g = P.groupby(["selector", "method", "k"]).mse.mean().unstack("k")
    g.to_csv(f"{out}/e5_{name}_mse.csv"); print(g[[c for c in [3, 8, 20, 40] if c in g.columns]].round(3).to_string())
    T = compare(D, "fa", others, ["aopt_comp", "random", "greedy_ridge"], [3, 8, 20], f"e5_{name}")
    T.to_csv(f"{out}/e5_{name}_fa_vs.csv", index=False); print("FA vs others (mse_other - mse_fa; <0 means FA worse):"); print(T[T.selector == "aopt_comp"].round(3).to_string(index=False))
