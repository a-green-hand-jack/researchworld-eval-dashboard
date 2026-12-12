"""Summary tables for the text (all derived from the delivered CSVs).
Usage: analyze_summary.py   (run from the repository root)
Writes results/analysis/:
  multiplier.csv   targeting multiplier uniform_depth / depth_min per board x rule x B x target filter ('common' = targets not first under any rule and
                   not dropped in the board's R1 target set; 'rule' = own_rank > 1 under that rule); median, IQR, n, feasible share; plans with depth_min <= 0.01 points are left out of the ratio (n_feasible counts the rest).
  e6_summary.csv   confidence price on HELM (per rule): medians over targets, share (and count) of targets reaching P(first) >= 0.9 / 0.95, and the paired per-target ratio depth_c/depth_c0.
  calib_summary.csv  gain quantiles per benchmark (stratum 'all') with CI, and feasible share / median depth per rule at the calibrated reach.
  R1_verdicts.csv  every *_R1.csv in one table (board column), variant 'inf' and 'both-feasible'."""
import glob, json, os
import numpy as np, pandas as pd
R, A = "results/", "results/analysis/"

# ---- multiplier
rows = []
for board, f, meta in [("helm", "e1_helm.csv", "e1_helm_meta.json"), ("olb6", "e1_olb6.csv", "e1_olb6_meta.json"), ("olb_fine", "e1_olb_fine.csv", "e1_olb_fine_meta.json")]:
    d = pd.read_csv(R + f); dropped = set(json.load(open(A + meta))["targets_dropped_first_under_some_rule"])
    d = d[d.off_rank <= 30]
    for rule in [r for r in d.rule.unique() if r != "mean"] + ["mean"]:
        x = d[d.rule == rule]
        for B in sorted(x.B.unique()):
            y = x[x.B == B]
            for filt, z in [("common", y[~y.target.isin(dropped)]), ("rule", y[y.own_rank > 1])]:
                ok = z[z.feas.astype(bool) & (z.depth_min > 0.01)]       # drop plans costing < 0.01 points (a tie-margin sliver; the ratio is meaningless there)
                mult = (ok.uniform_depth / ok.depth_min).replace(np.inf, np.nan)
                fin = mult.dropna()
                rows.append(dict(board=board, rule=rule, B=B, filter=filt, n_targets=len(z), n_feasible=len(ok), feasible_share=len(ok) / max(len(z), 1), n_uniform_finite=len(fin),
                                 median=fin.median(), q25=fin.quantile(.25), q75=fin.quantile(.75)))
pd.DataFrame(rows).round(4).to_csv(A + "multiplier.csv", index=False)

# ---- E6
e = pd.read_csv(R + "e6_helm.csv"); rows = []
for rule, g in e.groupby("rule"):
    rows.append(dict(rule=rule, n=len(g), median_p_none=g.p_none.median(), median_depth_noiseless=g.depth_c0.median(), median_p_first_noiseless_plan=g.p_first_c0.median(),
                     share_reach_90=g.c_90.notna().mean(), median_depth_90=g.depth_90.median(), median_c_90=g.c_90.median(),
                     share_reach_95=g.c_95.notna().mean(), median_depth_95=g.depth_95.median(), median_c_95=g.c_95.median(),
                     median_k_noiseless=g.k_c0.median(), median_k_90=g.k_90.median()))
# paired per-target ratio depth_c / depth_c0 (targets reaching the level; noiseless plans costing <= 0.01 points left out, as in the multiplier)
for r_ in rows:
    g = e[e.rule == r_["rule"]]; r_["n_reach_95"] = int(g.c_95.notna().sum()); r_["n_reach_90"] = int(g.c_90.notna().sum())
    for lev in ("90", "95"):
        h = g[g["c_" + lev].notna() & (g.depth_c0 > 0.01)]; q = h["depth_" + lev] / h.depth_c0
        r_["n_paired_" + lev] = len(h); r_["ratio_depth_" + lev + "_median"] = q.median(); r_["ratio_depth_" + lev + "_q25"] = q.quantile(.25); r_["ratio_depth_" + lev + "_q75"] = q.quantile(.75)
pd.DataFrame(rows).round(4).to_csv(A + "e6_summary.csv", index=False)

# ---- calibration
q = pd.read_csv(R + "calib_quantiles.csv"); q = q[q.stratum == "all"][["bench", "q", "n", "n_bases", "gain", "lo", "hi"]]
cr = pd.read_csv(R + "calib_reach.csv"); rows = []
for (qq, rule), g in cr.groupby(["q", "rule"]):
    rows.append(dict(q=qq, rule=rule, n=len(g), feasible_share=g.feas.astype(bool).mean(), median_depth_min=g[g.feas.astype(bool)].depth_min.median(), median_kstar=g[g.feas.astype(bool)].kstar.median()))
cs = pd.DataFrame(rows)
q.assign(table="gain_quantiles").to_csv(A + "calib_gain_quantiles.csv", index=False); cs.round(4).to_csv(A + "calib_reach_summary.csv", index=False)

# ---- R1 verdicts in one table
parts = []
for f in sorted(glob.glob(A + "e1_*_R1.csv")):
    t = pd.read_csv(f); t.insert(0, "board", os.path.basename(f)[3:-7]); parts.append(t)
pd.concat(parts).round(4).to_csv(A + "R1_verdicts.csv", index=False)
print(pd.read_csv(A + "multiplier.csv").query("B==100 and filter=='common'").to_string()); print(pd.DataFrame(rows).to_string())
