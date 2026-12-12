"""H4/C4: Bernoulli vs graph cluster randomisation vs randomised saturation on SBM graphs (E4). Paired within (graph, mechanism, estimator)."""
from common import *

d = add_gid(map_class(load("e04")))
d["mech"] = mech_label(d)
d["design"] = np.where(d.design_type == "bern", "bern", d.design_type + "-" + d.design_clustering.astype(str))
d["mu"] = d.graph_mu
key = ["gid", "mech", "estimator"]
b = d[d.design == "bern"].set_index(key)[["rmse", "bias", "bias_se", "sd", "bias1", "bias0", "sd1", "sd0"]]
x = d[d.design != "bern"].join(b, on=key, rsuffix="_bern")
x["log_rmse_ratio"] = np.log(x.rmse / x.rmse_bern)
x["abs_bias_ratio"] = x.bias.abs() / x.bias_bern.abs()
x["detectable"] = x.bias_bern.abs() > 3 * x.bias_se_bern
x["log_sd_ratio"] = np.log(x.sd / x.sd_bern)
x["nonlinear"] = x.mech_kind.isin(["sat_frac", "threshold", "sat_count"])
x.to_csv(os.path.join(OUT, "e04_paired.csv"), index=False)
out = {}
rows = []
for (des, est), s in x.groupby(["design", "estimator"]):
    for lab, sub in (("nonlinear", s[s.nonlinear]), ("lin_frac", s[s.mech_kind == "lin_frac"]), ("two_hop", s[s.mech_kind == "two_hop"])):
        det = sub[sub.detectable]
        r = dict(design=des, estimator=est, group=lab, n_cells=len(sub), n_detectable=len(det))
        if len(sub):
            m, lo, hi = boot_ci(sub.log_rmse_ratio.values, sub.gid.values, B=1000)
            r.update(median_log_rmse_ratio=m, lrr_lo=lo, lrr_hi=hi, rmse_ratio=float(np.exp(m)))
            m, lo, hi = boot_ci(sub.log_sd_ratio.values, sub.gid.values, B=1000)
            r.update(median_log_sd_ratio=m, lsd_lo=lo, lsd_hi=hi)
        if len(det) > 5:
            m, lo, hi = boot_ci(det.abs_bias_ratio.values, det.gid.values, B=1000)
            r.update(median_abs_bias_ratio=m, abr_lo=lo, abr_hi=hi)
        rows.append(r)
T = pd.DataFrame(rows).reindex(columns=["design", "estimator", "group", "n_cells", "n_detectable", "median_log_rmse_ratio", "lrr_lo", "lrr_hi", "rmse_ratio", "median_log_sd_ratio", "lsd_lo", "lsd_hi", "median_abs_bias_ratio", "abr_lo", "abr_hi"])
T.to_csv(os.path.join(OUT, "e04_design_summary.csv"), index=False)
sel = T[(T.estimator == "OLS_lin_f") & (T.group == "nonlinear")]
out["H4_OLS_lin_f_nonlinear"] = {r["design"]: dict(median_abs_bias_ratio=r.get("median_abs_bias_ratio"), ci=[r.get("abr_lo"), r.get("abr_hi")],
                                                 supported=bool(r.get("abr_hi", 9) < 1)) for r in sel.to_dict("records")}
out["H4_verdict"] = "supported" if all(v["supported"] for k, v in out["H4_OLS_lin_f_nonlinear"].items() if k in ("gcr-louvain", "sat-louvain")) else "not supported for all of GCR-Louvain and saturation (see table)"
# crossover table: median over mechanisms of log RMSE ratio, by (n, d, mu) for the main designs and estimators
cx = x[x.estimator.isin(["OLS_lin_f", "OLS_eng", "Hajek75", "DM"]) & x.nonlinear].groupby(["design", "estimator", "graph_n", "graph_d", "mu"]).log_rmse_ratio.median().reset_index()
cx["sign"] = np.sign(cx.log_rmse_ratio)
cx.to_csv(os.path.join(OUT, "e04_crossover.csv"), index=False)
# crossover in mu: for each (design, estimator, n, d) the smallest mu where ratio > 0 (design worse than Bernoulli)
rows = []
for (des, est, n, dd), s in cx.groupby(["design", "estimator", "graph_n", "graph_d"]):
    s = s.sort_values("mu")
    rows.append(dict(design=des, estimator=est, n=n, d=dd, ratios=[round(v, 3) for v in s.log_rmse_ratio], mus=list(s.mu),
                     first_mu_where_design_worse=(s.mu[s.log_rmse_ratio > 0].min() if (s.log_rmse_ratio > 0).any() else None)))
pd.DataFrame(rows).to_json(os.path.join(OUT, "e04_crossover_mu.json"), orient="records", indent=1)
# cluster quality: planted vs louvain vs lpa vs random (nonlinear, OLS_lin_f): median abs-bias ratio and rmse ratio
out["cluster_quality"] = T[(T.estimator == "OLS_lin_f") & (T.group == "nonlinear")][["design", "median_log_rmse_ratio", "lrr_lo", "lrr_hi", "median_abs_bias_ratio", "abr_lo", "abr_hi", "n_cells"]].round(3).to_dict("records")
save("c4_design.json", out)
print(json.dumps(out, indent=1, default=float)[:3500])
