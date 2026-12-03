"""C1 under the assignment mechanism (grid e18; PREREG.md addendum 4 B): Bernoulli(p) vs complete randomisation with round(pn) treated.
Writes results/summary/e18_cells.csv: per (response, d, p, design): bias, sd, sd/sqrt(sigma_tot^2 L/n), sandwich/iid coverage, R^2 of tau_hat on p_hat, sd ratio."""
import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); a = ap.parse_args()
if a.partial:
    from netgate.summ import load_partial
    df = load_partial("e18", "/hutian/work")
else:
    df = pd.read_parquet("results/raw/e18.parquet")
df["sig_tot"] = np.sqrt(df["out.sigma"].fillna(0) ** 2 + df["out.sigma_alpha"].fillna(0) ** 2)
df["resp"] = np.where(df["out.kappa"] == 0, "linear", np.where(df["out.shape"] == "thresh", "thresh", "convex")) + np.where(df["out.sigma"] > 0, "|idio", np.where(df["out.sigma_alpha"].fillna(0) > 0, "|alpha-only", "|noise-free"))
SC = 2.0


def wilson(k, n, z=1.96):
    ph = k / n; den = 1 + z * z / n; c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return ph, c - h, c + h


rows = []
for (resp, d, p, dk), g in df.groupby(["resp", "graph.d", "design.p", "design.kind"]):
    e = g["REG-L"] - g["tau"]
    sd = e.std(ddof=1)
    L = g["REG-L_L"].mean()
    row = dict(resp=resp, d=d, p=p, design=dk, n_rep=len(g), bias=e.mean(), bias_se=sd / np.sqrt(len(g)), sd=sd, sd_over_pred=sd / np.sqrt(g["sig_tot"].iloc[0] ** 2 * L / g["n_eff"].iloc[0]) if g["sig_tot"].iloc[0] > 0 else np.nan,
               sd_phat=g["p_obs"].std(ddof=1), r2_on_phat=float(np.corrcoef(g["p_obs"], g["REG-L"])[0, 1] ** 2) if g["p_obs"].std() > 0 else 0.0,
               rmse=float(np.sqrt((e ** 2).mean())), bias_pred=g["REG-L_biaspred"].mean())
    for nm, c in (("sandwich", "REG-L_se"), ("iid", "REG-L_se_iid")):
        if c in g:
            k = ((g["REG-L"] - 1.96 * g[c] <= g["tau"]) & (g["tau"] <= g["REG-L"] + 1.96 * g[c])).sum()
            row[f"cover_{nm}"], row[f"cover_{nm}_lo"], row[f"cover_{nm}_hi"] = wilson(k, len(g))
            row[f"se_{nm}_mean"] = g[c].mean()
    rows.append(row)
out = pd.DataFrame(rows)
b = out[out.design == "bern"].set_index(["resp", "d", "p"]); f = out[out.design == "fixed"].set_index(["resp", "d", "p"])
cmp_ = pd.DataFrame(dict(sd_bern=b.sd, sd_fixed=f.sd, ratio=b.sd / f.sd, bias_bern=b.bias, bias_fixed=f.bias, r2_phat_bern=b.r2_on_phat, bias_se=np.hypot(b.bias_se, f.bias_se),
                         sdp_bern=b.sd_over_pred, sdp_fixed=f.sd_over_pred, cov_sw_bern=b.cover_sandwich, cov_sw_fixed=f.cover_sandwich, cov_iid_bern=b.cover_iid, cov_iid_fixed=f.cover_iid)).reset_index()
out.to_csv("results/summary/e18_cells.csv", index=False); cmp_.to_csv("results/summary/e18_paired.csv", index=False)
pd.set_option("display.width", 220)
print(cmp_.round(3).to_string(index=False))
print("\nmedian sd ratio Bernoulli/fixed by response:\n", cmp_.groupby("resp")["ratio"].median().round(3))
