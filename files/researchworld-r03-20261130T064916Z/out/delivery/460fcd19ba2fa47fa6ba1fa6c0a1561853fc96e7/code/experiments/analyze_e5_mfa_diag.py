"""E5 MFA diagnostic: held-out likelihood by number of mixture components K, and MSE by K (12 splits).
usage: analyze_e5_mfa_diag.py RESULTS_DIR OUT_DIR"""
import sys, numpy as np, pandas as pd
res, out = sys.argv[1], sys.argv[2]
d = pd.read_csv(f"{res}/e5_mfa_diag.csv")
c = d.drop_duplicates("split")
cv = c[[f"cvll_K{i}" for i in range(1, 5)]]
best = cv.values.argmax(1) + 1
print("splits", c.split.nunique(), "K chosen by held-out likelihood:", np.bincount(best, minlength=5)[1:])
print("mean cvll by K", cv.mean().round(2).to_dict())
rows = []
for k, g in d.groupby("k"):
    for K in range(1, 5):
        diff = g[f"mse_K{K}"].values - g["mse_K1"].values
        rows.append(dict(k=k, K=K, mse=g[f"mse_K{K}"].mean(), diff_vs_K1=diff.mean(), se=diff.std(ddof=1) / np.sqrt(len(diff)) if K > 1 else 0.0, n=len(g)))
t = pd.DataFrame(rows); print(t.round(4).to_string(index=False))
t.to_csv(f"{out}/e5_mfa_diag_summary.csv", index=False)
