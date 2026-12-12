"""Summaries for C4 (design x learner), C6 (public graphs) and the n x d grid -> results/summary_*.csv, printed log."""
import glob
import os
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
R = os.path.join(os.path.dirname(__file__), "..", "results")
rd = lambda f: pd.read_csv(f, keep_default_na=False, na_values=[""])

# ---------------- C4 ----------------
fs = sorted(glob.glob(f"{R}/design_*.csv"))
if fs:
    d = pd.concat([rd(f) for f in fs], ignore_index=True)
    d["bias2"] = d.bias ** 2
    d["var"] = d.sd ** 2
    d.to_csv(f"{R}/summary_c4_all.csv", index=False)
    pd.set_option("display.width", 250)
    print("C4 cells (graph, mech):", d.groupby(["graph", "mech"]).ngroups, "R per cell", d.R.min(), "-", d.R.max())
    show = d[d.est.isin(["dm", "hajek", "frac", "frac_quad", "count_dm", "oracle", "spline_lin", "gbm", "rf", "knn"])]
    pv = show.pivot_table(index=["mech", "est"], columns="design", values="rmse", aggfunc="mean")
    print("\nRMSE (mean over graphs) by estimator x design")
    print(pv[["bernoulli", "cluster", "mixedp", "stag1", "stagK"]].round(3).to_string())
    pb = show.pivot_table(index=["mech", "est"], columns="design", values="bias", aggfunc="mean")
    print("\nbias (mean over graphs)")
    print(pb[["bernoulli", "cluster", "mixedp", "stag1", "stagK"]].round(3).to_string())
    hj = d[d.est == "hajek"][["graph", "mech", "design", "R", "n_nan", "bias", "sd", "rmse"]]
    print("\nHajek (NaN = no fully exposed unit of one arm):")
    print(hj.round(3).to_string())
    ci = d[d.est.isin(["frac", "frac_quad"])][["graph", "mech", "design", "est", "R", "bias", "sd", "cover_naive", "cover_hc", "cover_boot", "cover_naive_ctr", "cover_hc_ctr", "cover_boot_ctr", "width_naive", "width_hc", "width_boot", "se_naive_mean", "se_hc_mean", "se_boot_mean"]]
    ci.to_csv(f"{R}/summary_c4_ci.csv", index=False)
    print("\nCI coverage of the TRUE GATE (nominal 0.95), mean over graphs and mechanisms")
    print(ci.groupby(["design", "est"])[["cover_naive", "cover_hc", "cover_boot", "width_hc", "width_boot"]].mean().round(3).to_string())
    print("\nCoverage of the estimator's own simulated mean (isolates SE calibration from bias), mean over graphs and mechanisms")
    print(ci.groupby(["design", "est"])[["cover_naive_ctr", "cover_hc_ctr", "cover_boot_ctr"]].mean().round(3).to_string())
    print("MC SE of one coverage cell at R=%d: ~%.3f" % (ci.R.max(), (0.9 * 0.1 / ci.R.max()) ** 0.5))
    # structured vs flexible: endpoint bias magnitude under Bernoulli, uncovered endpoints
    st = d[(d.design == "bernoulli") & d.est.isin(["frac", "spline_lin", "frac_quad", "gbm", "rf", "knn"])]
    st = st.assign(kind=np.where(st.est.isin(["gbm", "rf", "knn"]), "non-extrapolating", "structured"))
    print("\nBernoulli: |bias| and RMSE, structured vs non-extrapolating learners (mean over graphs)")
    print(st.groupby(["mech", "kind"]).apply(lambda g: pd.Series(dict(abs_bias=g.bias.abs().mean(), rmse=g.rmse.mean()))).round(3).to_string())

# ---------------- C6 ----------------
fs = [f for f in sorted(glob.glob(f"{R}/public_*.csv")) if "public_ci" not in f]
if fs:
    p = pd.concat([rd(f) for f in fs], ignore_index=True)
    p["z"] = (p.bias - p.th_bias) / p.se_bias
    p["bias2"] = p.bias ** 2
    p["var"] = p.sd ** 2
    p.to_csv(f"{R}/summary_c6_public.csv", index=False)
    print("\nC6: public-graph cells", p.groupby(["graph", "sweep", "sweep_value", "mech", "beta_deg"]).ngroups,
          "| exact projection vs simulated bias: frac |z|>3 =", (p.z.abs() > 3).mean().round(3),
          "| median |bias - th|", (p.bias - p.th_bias).abs().median().round(4))
    t = p[p.est.isin(["frac", "count_dm", "frac_deg", "count"]) & (p.beta_deg == 0.5) & p.mech.isin(["sat", "thresh75"])]
    print(t.pivot_table(index=["graph", "sweep", "sweep_value", "dbar", "d_harm", "mech"], columns="est", values="rmse").round(3).to_string())

# ---------------- n x d grid ----------------
fs = sorted(glob.glob(f"{R}/nsweep_*.csv"))
if fs:
    q = rd(fs[0])
    nl = q[q.block == "nsweep_null"].copy()
    nl["ratio"] = nl.sd ** 2 / nl.th_var_iid
    nl["d_over_n"] = nl.dbar / nl.n
    print("\nn x d grid, null variance: sim/theory by (n, d)")
    print(nl[nl.est == "frac"].pivot_table(index="n", columns="d_req", values="ratio").round(3).to_string())
    m = q[(q.block == "nsweep_main") & (q.est == "frac")].copy()
    m["z"] = (m.bias - m.th_bias) / m.se_bias
    print("\nn x d grid, bias (frac) sim | th:")
    print(m.pivot_table(index=["mech", "n"], columns="d_req", values="bias").round(3).to_string())
    print(m.pivot_table(index=["mech", "n"], columns="d_req", values="th_bias").round(3).to_string())

# ---------------- Hajek where it exists ----------------
fs = sorted(glob.glob(f"{R}/hajek_er_*.csv"))
if fs:
    h = pd.concat([rd(f) for f in fs], ignore_index=True)
    h["bias2"] = h.bias ** 2
    h["var"] = h.sd ** 2
    h.to_csv(f"{R}/summary_hajek_er.csv", index=False)
    print("\nHajek (full exposure) vs OLS and oracle, ER n=2000 Bernoulli(.5): RMSE by mean degree (NaN = no fully exposed unit in every replicate)")
    print(h[h.est.isin(["dm", "hajek", "frac", "count_dm", "oracle"])].pivot_table(index=["mech", "dbar"], columns="est", values="rmse", dropna=False).round(3).to_string())
    print("replications with a defined Hajek estimate (R - n_nan):")
    print(h[h.est == "hajek"].assign(defined=lambda x: x.R).pivot_table(index="mech", columns="dbar", values="defined").round(0).to_string())
    print("Hajek bias / sd:")
    print(h[h.est == "hajek"].pivot_table(index=["mech", "dbar"], values=["bias", "sd", "se_bias"]).round(3).to_string())

# ---------------- C6: assignment-respecting CI coverage on the public graphs ----------------
fs = sorted(glob.glob(f"{R}/public_ci_*.csv"))
if fs:
    c = pd.concat([rd(f) for f in fs], ignore_index=True)
    c = c[c.est.isin(["frac", "frac_quad", "frac_deg"]) & c.cover_hc.notna()]
    c.to_csv(f"{R}/summary_c6_ci.csv", index=False)
    print("\nPublic graphs: CI coverage of the TRUE GATE and of the estimator's own mean (nominal .95), R=%d per cell" % c.R.max())
    cols = ["cover_naive", "cover_hc", "cover_boot", "cover_naive_ctr", "cover_hc_ctr", "cover_boot_ctr", "width_hc", "width_boot"]
    print(c.groupby(["graph", "setting", "est"])[cols].mean().round(3).to_string())
    print("per cell (frac):")
    print(c[c.est == "frac"][["graph", "setting", "n", "dbar", "mech", "beta_deg", "bias", "sd", "cover_hc", "cover_boot", "cover_hc_ctr", "cover_boot_ctr", "se_hc_mean", "se_boot_mean"]].round(3).to_string())
