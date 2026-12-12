"""D1 false-positive curve in the correct-model slice (grid e14) and the noise-aware D1 (PREREG.md addendum 2, C); true-positive side on the e7 draws (grid e7z).
Writes results/summary/d1fp_curve.csv and d1fp_e7z.csv."""
import argparse
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, ".")
ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); a = ap.parse_args()


def load(g):
    if a.partial:
        from netgate.summ import load_partial
        return load_partial(g, "/hutian/work")
    return pd.read_parquet(f"results/raw/{g}.parquet")


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan, np.nan
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return ph, c - h, c + h


def flags(df):
    df = df.copy()
    df["Zsum"] = np.sqrt(df["d_hm"] / (df["design.p"] * (1 - df["design.p"])))
    df["flag"] = df["d1"] > 0.10 * np.maximum(df["REG-L"].abs(), df["sd_y"])
    df["flag_na"] = df["flag"] & (df["d1_z"] > 2)
    df["flag_z"] = df["d1_z"] > 2
    return df


d = flags(load("e14"))
d["Zbin"] = pd.qcut(d["Zsum"], 5, duplicates="drop")
rows = []
for by, key in [("all", None), ("Zsum", "Zbin"), ("p", "design.p"), ("graph", "graph.kind"), ("sigma", "out.sigma")]:
    groups = [("all", d)] if key is None else [(str(k), g) for k, g in d.groupby(key, observed=True)]
    for nm, g in groups:
        for fl in ["flag", "flag_na", "flag_z"]:
            ph, lo, hi = wilson(int(g[fl].sum()), len(g))
            rows.append(dict(by=by, part=nm, Zsum=float(g["Zsum"].mean()), flag=fl, n=len(g), fp_rate=ph, lo=lo, hi=hi))
fp = pd.DataFrame(rows)
fp.to_csv("results/summary/d1fp_curve.csv", index=False)
pd.set_option("display.width", 200)
print("correct-model false-positive rates (bias = 0):\n", fp[fp["by"].isin(["all", "Zsum"])].pivot_table(index=["by", "part"], columns="flag", values="fp_rate", sort=False).round(3))
print("\nby p:\n", fp[fp["by"] == "p"].pivot_table(index="part", columns="flag", values="fp_rate").round(3))
print("\nreplicates:", len(d), " median d1_z %.2f, share d1_z>2 %.3f" % (d["d1_z"].median(), d["flag_z"].mean()))
# true-positive side on the e7 draws
try:
    z = flags(load("e7z"))
except Exception as e:  # not run yet
    print("e7z not available:", e)
    sys.exit(0)
cellk = ["graph.kind", "graph.d", "design.p", "out.kappa", "out.shape", "out.w2", "out.sigma", "out.sigma_alpha", "out.kind"]
cellk = [c for c in cellk if c in z]
z["err"] = z["REG-L"] - z["tau"]
z["cell_bias"] = z.groupby(cellk, dropna=False)["err"].transform("mean")
z["pos"] = z["cell_bias"].abs() > 0.10 * 2.0
rows = []
for nm, g in [("all", z)] + [(k, g) for k, g in z.groupby("graph.kind")]:
    for fl in ["flag", "flag_na", "flag_z"]:
        tpr = wilson(int(g.loc[g["pos"], fl].sum()), int(g["pos"].sum()))
        fpr = wilson(int(g.loc[~g["pos"], fl].sum()), int((~g["pos"]).sum()))
        rows.append(dict(part=nm, flag=fl, n_pos=int(g["pos"].sum()), n_neg=int((~g["pos"]).sum()), tpr=tpr[0], tpr_lo=tpr[1], tpr_hi=tpr[2],
                         fpr=fpr[0], fpr_lo=fpr[1], fpr_hi=fpr[2]))
tp = pd.DataFrame(rows)
for sc in ["d1", "d1_z", "Zsum"]:
    ok = z[sc].notna()
    tp.loc[len(tp)] = dict(part="all", flag=f"AUC:{sc}", n_pos=int(z.loc[ok, "pos"].sum()), n_neg=int((~z.loc[ok, "pos"]).sum()), tpr=roc_auc_score(z.loc[ok, "pos"], z.loc[ok, sc]))
tp.to_csv("results/summary/d1fp_e7z.csv", index=False)
print("\ne7 draws: flag rates among bias-positive (|bias|>0.1*scale) and negative cells:\n", tp[tp["part"] == "all"].round(3).to_string(index=False))
print("positive base rate: %.3f" % z["pos"].mean())
