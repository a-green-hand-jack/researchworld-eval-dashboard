"""C4 (design crossover) from results/summary/e4_design_cells.csv: pools the 3 graph instances of a setting (h, p, design config, outcome, estimator): bias and
RMSE are averages over instances (SE = sqrt(sum se^2)/k; RMSE = sqrt(mean rmse^2), delta-method SE), coverage = mean over instances.
Then each cluster / saturation configuration vs Bernoulli at the same (h, p, outcome, estimator): |bias| ratio and the verdict "cuts bias" (design.md C4:
ratio < 1 with |bias_B| - |bias_C| > 2 SE, SE of the difference of absolute biases), log-RMSE difference with SE (independent designs: SEs add) and the
smaller-RMSE design (decided only beyond 2 SE). Output: c4_pooled.csv, c4_vs_bernoulli.csv."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C
SUM = os.path.join(C.RES, "summary")

def main():
    parts = []
    for grid in ("e4_design", "e4b_wide"):   # e4b_wide: wide-spread saturation arm (amendment 8); its Bernoulli comparators are those of e4_design
        g = pd.read_csv(os.path.join(SUM, grid + "_cells.csv"), keep_default_na=False, na_values=[""]); g["grid"] = grid
        specs = json.load(open(os.path.join(C.RES, grid, "specs.json")))
        ex = pd.DataFrame([dict(cell="cell_%05d.parquet" % i, h_in=sp["extra"]["h_in"], k_req=sp["extra"]["k_req"], noise=sp["extra"]["noise"], spread_req=sp["extra"]["spread_req"],
                                config=sp["tag"]) for i, sp in enumerate(specs)])
        g = g.merge(ex, on="cell", how="left"); assert g.h_in.notna().all(); parts.append(g)
    cm = pd.read_csv(os.path.join(SUM, "e4_corner_mass_cells.csv"))   # outcome-free exposure shape per cell (corner_mass.py)
    s = pd.concat(parts, ignore_index=True)
    s = s.merge(cm[["grid", "cell", "share_hi", "share_lo", "sd_x", "mean_x"]], on=["grid", "cell"], how="left"); assert s.share_hi.notna().all()
    s.loc[s.config == "sat_wide", "config"] = "sat_" + s.design   # sat_satw, sat_satu
    # cells where the estimator is undefined in many draws (e.g. k=2 clusters: all-control / all-treated draws; Hajek with no unit at full exposure): RMSE is
    # conditional on the defined draws; `frac_defined` = R / (R + n_nan) is reported, and settings with < 20 defined draws in any instance are dropped.
    s = s[s.R >= 20].copy()
    s["cfg"] = s.config + "_k" + s.k_req.astype(int).astype(str) + "_q" + s.noise.astype(str) + "_s" + s.spread_req.astype(str)
    s["level_sd"] = s.spread
    s.loc[s.config == "bern", "cfg"] = "bern"
    cov = [c for c in s.columns if c.startswith("cov_") or c.startswith("width_")]
    k = ["h_in", "p", "config", "cfg", "k_req", "noise", "spread_req", "outcome", "estimator"]
    g = s.groupby(k, dropna=False)
    o = g.agg(k_inst=("bias", "size"), R=("R", "sum"), n_nan=("n_nan", "sum"), bias=("bias", "mean"), bias2=("bias", lambda v: float((v ** 2).mean())), bias_se2=("bias_se", lambda v: float((v ** 2).sum())),
              rmse=("rmse", lambda v: float(np.sqrt((v ** 2).mean()))), rmse_se2=("rmse_se", lambda v: float((v ** 2).sum())), sd=("sd", "mean"), gate=("gate", "mean"),
              cut_frac=("cut_frac", "mean"), level_sd=("level_sd", "mean"), harm_deg=("harm_deg", "mean"), alpha_sd=("alpha_sd", "mean"), sigma=("sigma", "mean"), n=("n", "mean"), n_clusters=("n_clusters", "mean"), share_hi=("share_hi", "mean"), share_lo=("share_lo", "mean"), sd_x=("sd_x", "mean"), mean_x=("mean_x", "mean"), L_mean=("L_mean", "mean"), **{c: (c, "mean") for c in cov}).reset_index()
    o["frac_defined"] = o.R / (o.R + o.n_nan)
    # bias / variance split of the squared error (share of the pooled MSE carried by the instance-level squared bias, mean over instances of bias^2 / rmse^2; the rest is variance)
    o["bias_sq_share"] = o.bias2 / o.rmse ** 2; o = o.drop(columns="bias2")
    # variance against the leverage law: r_L = sqrt(n sd^2 / (sigma_eff^2 L_mean)), L_mean the realised design leverage of this cell's design (cluster / saturation included);
    # sigma_eff^2 = sigma^2 + .64 alpha_sd^2 (not valid on SBM when alpha_sd > 0: block effects interact with the design; use lin0 / sat0 rows, alpha_sd = 0, for the law)
    o["emp_nVar"] = o.n * o.sd ** 2; o["r_L"] = np.sqrt(o.emp_nVar / ((o.sigma ** 2 + 0.64 * o.alpha_sd ** 2) * o.L_mean))
    o["bias_se"] = np.sqrt(o.bias_se2) / o.k_inst; o["rmse_se"] = np.sqrt(o.rmse_se2) / o.k_inst; o = o.drop(columns=["bias_se2", "rmse_se2"])
    # closed form of the saturation leverage (theory.L_sat: neighbours share the cluster level, equal degree d = harmonic mean degree) for saturation rows; approximation when cut_frac > 0
    from gatelib import theory
    sat_rows = o.config.str.startswith("sat")
    o["L_sat_closed"] = np.nan
    o.loc[sat_rows, "L_sat_closed"] = [theory.L_sat(r.p, r.level_sd ** 2, r.harm_deg) for r in o[sat_rows].itertuples()]
    # same ratio against the closed form (cut-free, many-cluster limit): not a valid comparator when edges cross clusters
    o["r_Lclosed"] = np.sqrt(o.emp_nVar / ((o.sigma ** 2 + 0.64 * o.alpha_sd ** 2) * o.L_sat_closed))
    # per-instance bias ratio to the Bernoulli cell of the same instance (same graph, h, p): reg_frac on the non-zero-bias outcomes (idea review 6, ask 2)
    ins = s[(s.estimator == "reg_frac") & ~s.outcome.isin(["lin", "lin0"])]
    ib = ins[ins.cfg == "bern"][["h_in", "p", "gseed", "outcome", "bias", "bias_se", "rmse", "L_mean", "share_hi", "share_lo"]].rename(columns=lambda c: c if c in ("h_in", "p", "gseed", "outcome") else c + "_B")
    ic = ins[ins.cfg != "bern"].merge(ib, on=["h_in", "p", "gseed", "outcome"])
    ic["abs_bias_ratio"] = ic.bias.abs() / ic.bias_B.abs(); ic["rmse_ratio"] = ic.rmse / ic.rmse_B; ic["L_ratio"] = ic.L_mean / ic.L_mean_B
    ic[["grid", "cell", "h_in", "p", "gseed", "config", "cfg", "k_req", "noise", "spread_req", "level_sd", "cut_frac", "outcome", "R", "n_nan", "bias", "bias_se", "bias_B", "bias_se_B", "abs_bias_ratio",
        "rmse", "rmse_B", "rmse_ratio", "L_mean", "L_mean_B", "L_ratio", "share_hi", "share_lo", "share_hi_B", "share_lo_B"]].to_csv(os.path.join(SUM, "c4_instance_ratios.csv"), index=False, float_format="%.5g")
    o = o[o.k_inst == 3].copy()   # every instance present (a dropped instance would change the population of graphs)
    assert o.R.min() >= 60
    o.to_csv(os.path.join(SUM, "c4_pooled.csv"), index=False, float_format="%.5g")
    b = o[o.cfg == "bern"].drop(columns=["config", "cfg", "k_req", "noise", "spread_req"]).rename(columns=lambda c: c if c in ("h_in", "p", "outcome", "estimator") else c + "_B")
    c = o[o.cfg != "bern"].merge(b, on=["h_in", "p", "outcome", "estimator"])
    c["abs_bias_ratio"] = c.bias.abs() / c.bias_B.abs()
    c["abs_bias_diff"] = c.bias_B.abs() - c.bias.abs(); c["abs_bias_diff_se"] = np.sqrt(c.bias_se ** 2 + c.bias_se_B ** 2)
    c["cuts_bias"] = c.abs_bias_diff > 2 * c.abs_bias_diff_se
    c["raises_bias"] = c.abs_bias_diff < -2 * c.abs_bias_diff_se
    # lin / lin0 have zero exact bias under every design (the ratio is noise on a zero): the *_nz columns are NaN there; the unsuffixed columns are kept (as before)
    c["zero_bias_outcome"] = c.outcome.isin(["lin", "lin0"])
    for u in ("abs_bias_ratio", "cuts_bias", "raises_bias"):
        c[u + "_nz"] = c[u].astype(float).where(~c.zero_bias_outcome)
    c["dlog_rmse"] = np.log(c.rmse / c.rmse_B); c["dlog_rmse_se"] = np.sqrt((c.rmse_se / c.rmse) ** 2 + (c.rmse_se_B / c.rmse_B) ** 2)
    c["rmse_winner"] = np.where(c.dlog_rmse < -2 * c.dlog_rmse_se, "design", np.where(c.dlog_rmse > 2 * c.dlog_rmse_se, "bernoulli", "tie"))
    c.to_csv(os.path.join(SUM, "c4_vs_bernoulli.csv"), index=False, float_format="%.5g")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    f = c[c.estimator == "reg_frac"]
    print(f.groupby(["config", "outcome"]).agg(cells=("rmse_winner", "size"), cut_bias=("cuts_bias", "mean"), raises_bias=("raises_bias", "mean"),
          design_wins=("rmse_winner", lambda v: (v == "design").mean()), bern_wins=("rmse_winner", lambda v: (v == "bernoulli").mean())).round(2).to_string())
if __name__ == "__main__": main()
