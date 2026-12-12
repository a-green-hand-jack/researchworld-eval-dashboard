"""E2 (setting B, sparse matrix with availability constraint).  usage: python3 experiments/analyze_e2.py B <out_dir>   (exploratory, PREREG amendment 1)
Per-model MSE (history-standardised) averaged over the splits in which the model was held out; paired bootstrap over held-out models, Holm over the printed family per table."""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

out = sys.argv[-1]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob("/hutian/results/e2_B_[0-9].parquet"))], ignore_index=True)
print("splits", D.split.nunique(), "models", D.model.nunique(), "median |O_m|", D.drop_duplicates("model").n_obs.median())
P = per_model(D, ["selector", "method", "k"], ["mse", "mse_raw", "mae", "cov90"])
bt = Boot(P.model.unique())
tab = P.groupby(["selector", "method", "k"]).agg(mse=("mse", "mean"), n=("model", "nunique")); tab["rmse"] = np.sqrt(tab.mse); tab.to_csv(f"{out}/e2_B_mse.csv")
print(np.sqrt(P.groupby(["method", "selector", "k"]).mse.mean().unstack("k")).round(3).to_string())
rows = []
for m in ["fa", "ridge", "knn"]:
    for s in [s for s in P.selector.unique() if s != "random"]:
        for k in sorted(P.k.unique()):
            a = P[(P.selector == s) & (P.method == m) & (P.k == k)]; b = P[(P.selector == "random") & (P.method == m) & (P.k == k)]
            ab = a.merge(b, on="model", suffixes=("_s", "_r"))
            if len(ab) < 10: continue
            v = bt.vec(ab.assign(d=ab.mse_s - ab.mse_r, model=ab.model), "d"); r = bt.stat(v); rows.append(dict(method=m, selector=s, k=k, rel=r["mean"] / ab.mse_r.mean(), **r))
S = pd.DataFrame(rows); fm = (S.method == "fa").values
S["p_holm"] = np.nan; S.loc[fm, "p_holm"] = holm(S.p[fm].values)[1]  # Holm family: FA, 5 selectors x 7 k
S.to_csv(f"{out}/e2_B_selector_vs_random.csv", index=False); print("\nselector minus random (MSE; negative = better):\n", S[S.method == "fa"].round(4).to_string())
rows = []
for s in ["random", "aopt_comp", "greedy_ridge"]:
    for o in ["ridge", "knn", "mean"]:
        for k in sorted(P.k.unique()):
            a = P[(P.selector == s) & (P.method == "fa") & (P.k == k)]; b = P[(P.selector == s) & (P.method == o) & (P.k == k)]
            ab = a.merge(b, on="model", suffixes=("_f", "_o"))
            if len(ab) < 10: continue
            r = bt.stat(bt.vec(ab.assign(d=ab.mse_f - ab.mse_o), "d")); rows.append(dict(selector=s, other=o, k=k, **r))
F = pd.DataFrame(rows); F["p_holm"] = holm(F.p.values)[1]  # Holm family: all FA-vs-other rows
F.to_csv(f"{out}/e2_B_fa_vs_others.csv", index=False); print("\nFA minus other method (positive = FA worse):\n", F.round(4).to_string())
cv = D[(D.method == "fa") & (D.selector != "random")].groupby(["selector", "k"]).cov90.mean().unstack("k"); cv.to_csv(f"{out}/e2_B_coverage.csv"); print("\nnominal-90% coverage of the FA interval:\n", cv.round(3).to_string())
