"""C4: n-dependence at fixed degree across graph families (grid e16; PREREG.md addendum 2, E).
Writes results/summary/n_fixed_d.csv: per cell bias, exact projection bias, sd, sd / sqrt(sigma^2 L / n) (linear cells), coverage-free."""
import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); a = ap.parse_args()
if a.partial:
    from netgate.summ import load_partial
    df = load_partial("e16", "/hutian/work")
else:
    df = pd.read_parquet("results/raw/e16.parquet")
df["mech"] = df["tag"]
rows = []
for key, g in df.groupby(["graph.kind", "graph.d", "graph.n", "mech"]):
    kind, d, n, mech = key
    for nm in ["REG-L", "REG-O"]:
        e = (g[nm] - g["tau"]).to_numpy()
        sig = float(g["out.sigma"].iloc[0])
        Lp = float(g[nm + "_L"].mean())
        rows.append(dict(graph=kind, d=d, n=n, mech=mech, est=nm, n_rep=len(e), d_hm=float(g["d_hm"].mean()), bias=e.mean(), bias_se=e.std(ddof=1) / np.sqrt(len(e)),
                         bias_exact=float(g[nm + "_biaspred"].mean()), sd=e.std(ddof=1), sd_pred_iid=float(np.sqrt(sig ** 2 * Lp / n)), L=Lp,
                         sd_ratio=e.std(ddof=1) / np.sqrt(sig ** 2 * Lp / n),
                         se_sandwich_ratio=float(g[nm + "_se"].mean() / e.std(ddof=1)) if nm + "_se" in g else np.nan,
                         se_iid_ratio=float(g[nm + "_se_iid"].mean() / e.std(ddof=1)) if nm + "_se_iid" in g else np.nan,
                         ball2=float(g["ball2"].mean()) if "ball2" in g else np.nan))
out = pd.DataFrame(rows)
out.to_csv("results/summary/n_fixed_d.csv", index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
L = out[(out["est"] == "REG-L")]
print("sd / sqrt(sigma^2 L / n), linear cells (REG-L):\n", L[L["mech"] == "linear"].pivot_table(index=["graph", "d"], columns="n", values="sd_ratio").round(3))
for mech in ["convex", "threshold"]:
    print(f"\nbias (measured) and exact projection bias, {mech}, REG-L:")
    t = L[L["mech"] == mech]
    print(t.pivot_table(index=["graph", "d"], columns="n", values="bias").round(3))
    print(t.pivot_table(index=["graph", "d"], columns="n", values="bias_exact").round(3))
print("\nsandwich se / sd (REG-L, linear):\n", L[L["mech"] == "linear"].pivot_table(index=["graph", "d"], columns="n", values="se_sandwich_ratio").round(3))

# d^2/n test: sandwich-se calibration against d^2/n (linear cells, REG-L; both d and n vary)
Ll = L[L["mech"] == "linear"].copy()
Ll["d2_over_n"] = Ll["d"] ** 2 / Ll["n"]
Ll["bin"] = pd.cut(Ll["d2_over_n"], [0, 0.01, 0.03, 0.1, 0.3, 1, 2]).astype(str)
bins = Ll.groupby("bin", observed=True).agg(cells=("d2_over_n", "size"), sandwich_se_over_sd=("se_sandwich_ratio", "mean"), iid_se_over_sd=("se_iid_ratio", "mean"), sd_ratio=("sd_ratio", "mean")).reset_index()
bins.to_csv("results/summary/n_d2n_bins.csv", index=False)
print("\nsandwich se / sd by d^2/n:\n", bins.round(3))
