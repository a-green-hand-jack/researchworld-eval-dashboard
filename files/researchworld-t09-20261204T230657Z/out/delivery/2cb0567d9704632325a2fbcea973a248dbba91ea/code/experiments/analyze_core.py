"""Summaries behind C0-C3 from results/core_*.csv -> results/summary_*.csv (and a text log)."""
import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

R = os.path.join(os.path.dirname(__file__), "..", "results")
files = [f for f in glob.glob(f"{R}/core_*.csv") if "quick" not in f]
df = pd.concat([pd.read_csv(f, keep_default_na=False, na_values=[""]) for f in files], ignore_index=True)
print("files", [os.path.basename(f) for f in files], "rows", len(df))

# ---------- H1: variance law in the iid-noise null ----------
nl = df[df.block == "null"].copy()
nl["var_sim"] = nl.sd ** 2
nl["ratio_exact"] = nl.var_sim / nl.th_var_iid           # general leverage c'M^-1c
nl["ratio_closed"] = nl.var_sim / nl.closed_var          # closed forms for frac / count
nl["se_ratio"] = 2 * nl.se_sd / nl.sd * nl.ratio_exact   # MC SE of the ratio (var = sd^2)
nl["z_exact"] = (nl.ratio_exact - 1) / nl.se_ratio
nl["arith_mean_deg_ratio"] = nl.var_sim / (1.0 / (nl.n * 0.25) * (1 + nl.dbar))   # arithmetic-mean-degree alternative (frac)
nl.to_csv(f"{R}/summary_h1_null.csv", index=False)
print("\nH1 null: ratio sim/theory by graph and feature map (mean, min, max over degrees)")
print(nl.groupby(["graph", "est"]).ratio_exact.agg(["mean", "min", "max", "count"]).round(3).to_string())
fr = nl[nl.est == "frac"]
print("\nfrac: harmonic vs arithmetic mean degree in the formula, mean |log ratio|")
print(fr.assign(lh=np.abs(np.log(fr.ratio_closed)), la=np.abs(np.log(fr.arith_mean_deg_ratio))).groupby("graph")[["lh", "la"]].mean().round(3).to_string())

# ---------- H1 het-only (sigma=0) ----------
ht = df[(df.block == "het") & df.est.isin(["frac", "count", "frac_int", "both"])].copy()
ht["var_sim"] = ht.sd ** 2
ht["ratio_sandwich"] = ht.var_sim / ht.th_var_sw
ht["d_over_n"] = ht.dbar / ht.n
ht.to_csv(f"{R}/summary_h1_het.csv", index=False)
print("\nH1 sigma=0 heterogeneity-only: sim var / independence-sandwich var, by d/n")
print(ht.groupby(["graph", "est", pd.cut(ht.d_over_n, [0, 0.005, 0.02, 0.1])], observed=True).ratio_sandwich.mean().round(3).unstack().to_string())

# ---------- H2: exact projection vs simulated bias ----------
m = df[df.th_bias.notna() & df.block.isin(["main", "psweep", "het"]) & (df.sigma > 0)].copy()
m["z"] = (m.bias - m.th_bias) / m.se_bias
m["abs_err"] = (m.bias - m.th_bias).abs()
m["rel_err"] = m.abs_err / np.maximum(m.th_bias.abs(), 0.05)
print("\nH2 exact projection vs simulation: cells", len(m), "| median |bias-th|", m.abs_err.median().round(4),
      "| frac |z|>3:", (m.z.abs() > 3).mean().round(3), "| corr", np.corrcoef(m.bias, m.th_bias)[0, 1].round(5))
print(m.groupby("est").agg(cells=("z", "size"), med_abs_err=("abs_err", "median"), p90_abs_err=("abs_err", lambda x: x.quantile(.9)),
                           max_abs_err=("abs_err", "max"), frac_z3=("z", lambda x: (x.abs() > 3).mean())).round(4).to_string())
m.to_csv(f"{R}/summary_h2_bias_match.csv", index=False)

# H2 summaries vs exact bias for the fraction feature: rank correlations with |exact bias|
s = df[(df.block == "main") & (df.est == "frac") & df.th_bias.notna() & df.kappa_s.notna() & (df.beta_deg == 0) & (df.mech != "count")].copy()
s["abs_bias"] = s.th_bias.abs()
s["abs_kappa"] = s.kappa_s.abs()
s["amp"] = s.abs_kappa * np.sqrt(s.dbar)         # curvature amplified by distance/spread (spread ~ 1/sqrt(d))
s["unc010"] = 1 - s.cov010
s["unc025"] = 1 - s.cov025
s["kappa_unc025"] = s.abs_kappa * s.unc025
print("\nH2 cheap summaries: Spearman rho with |exact bias| (fraction feature, beta_deg=0, cells=%d)" % len(s))
rows = []
for name in ["abs_kappa", "amp", "unc010", "unc025", "kappa_unc025", "dbar", "p"]:
    rho = spearmanr(s[name], s.abs_bias)[0] if s[name].nunique() > 1 else np.nan
    rows.append((name, rho))
# mechanism label as predictor: rank by label mean |bias| (in-sample, generous to the label)
lab_mean = s.groupby("mech").abs_bias.transform("mean")
rows.append(("mech_label(in-sample mean)", spearmanr(lab_mean, s.abs_bias)[0]))
# nominal degree level (grid value), so graphs share levels; leave-one-graph-out lookup of mean |bias| by (label, level)
s["lvl"] = s.dbar.apply(lambda v: min([5, 10, 20, 40, 80, 160], key=lambda g: abs(g - v)))
loo = np.full(len(s), np.nan)
for g in s.graph.unique():
    te = (s.graph == g).values
    tab = s[~te].groupby(["mech", "lvl"]).abs_bias.mean()
    loo[te] = [tab.get((m_, l_), np.nan) for m_, l_ in zip(s.mech[te], s.lvl[te])]
ok = ~np.isnan(loo)
rows.append(("mech_label x nominal d (leave-one-graph-out lookup)", spearmanr(loo[ok], s.abs_bias[ok])[0]))
sm = pd.DataFrame(rows, columns=["predictor", "spearman_with_abs_exact_bias"])
sm.to_csv(f"{R}/summary_h2_summaries.csv", index=False)
print(sm.round(3).to_string())

# ---------- H3 / C3: variance vs bias^2 per feature map under degree-dependent baselines ----------
c3 = df[(df.block == "main") & (df.sigma > 0)].copy()
c3["bias2"] = c3.bias ** 2
c3["var"] = c3.sd ** 2
c3["mse"] = c3.rmse ** 2
c3.to_csv(f"{R}/summary_c3_frontier.csv", index=False)
print("\nC3: bias^2 / var by feature map and beta_deg (median over all main cells, one-hop mechanisms)")
t = c3[c3.est.isin(["frac", "count", "count_dm", "frac_deg", "count_deg", "frac_quad", "frac_int", "both"])]
print(t.groupby(["beta_deg", "est"]).apply(lambda g: pd.Series(dict(med_bias2=g.bias2.median(), med_var=g["var"].median(),
      med_rmse=g.rmse.median(), frac_bias2_gt_var=(g.bias2 > g["var"]).mean()))).round(4).to_string())
