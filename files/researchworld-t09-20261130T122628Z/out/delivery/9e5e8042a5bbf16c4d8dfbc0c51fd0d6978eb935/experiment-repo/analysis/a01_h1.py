"""H1: sampling law of OLS(z,f); graph-correlated noise."""
from common import *

d = load("e01")
d = d[d.estimator == "OLS_lin_f"].copy()
d["gid"] = d.graph_kind + "|" + d.graph_n.astype(str) + "|" + d.graph_seed.astype(str) + "|" + d.g_mean_deg.round(2).astype(str)
d["sig_eff"] = np.sqrt(d.sigma ** 2 + d.mech_sa ** 2)
d["pred_sd"] = d.sig_eff * np.sqrt((1 + d.g_harm_deg) / (d.n * d.design_p * (1 - d.design_p)))
d["ratio"] = d.sd / d.pred_sd
d["ratio_se"] = d.ratio / np.sqrt(2 * (d.n_rep - 1))
base = d[(d.rho == 0)]
out = {}
for lab, sub in (("sa0", base[base.mech_sa == 0]), ("sa1", base[base.mech_sa == 1]), ("all_rho0", base)):
    med, lo, hi = boot_ci(sub.ratio.values, sub.gid.values)
    out[lab] = dict(n_cells=len(sub), median_ratio=med, ci=[lo, hi], share_within_10pct=float(((sub.ratio > .9) & (sub.ratio < 1.1)).mean()),
                    share_within_5pct=float(((sub.ratio > .95) & (sub.ratio < 1.05)).mean()), mean_ratio=float(sub.ratio.mean()))
# slope of log SD on log n, controlling log pred without n
s = base[base.mech_sa == 0].copy()
s["ln_sd_adj"] = np.log(s.sd) - 0.5 * np.log(1 + s.g_harm_deg) - np.log(s.sigma) + 0.5 * np.log(s.design_p * (1 - s.design_p))
X = np.c_[np.ones(len(s)), np.log(s.n)]
beta = np.linalg.lstsq(X, s.ln_sd_adj.values, rcond=None)[0]
gids = s.gid.values
rng = np.random.default_rng(1)
ug = np.unique(gids)
bs = []
for _ in range(1000):
    pick = rng.choice(ug, len(ug))
    idx = np.concatenate([np.flatnonzero(gids == g) for g in pick])
    bs.append(np.linalg.lstsq(X[idx], s.ln_sd_adj.values[idx], rcond=None)[0][1])
out["slope_logsd_logn"] = dict(est=float(beta[1]), ci=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))], target=-0.5)
# by factor
for f in ("graph_kind", "design_p", "sigma"):
    out["by_" + f] = base[base.mech_sa == 0].groupby(f).ratio.agg(["median", "min", "max", "count"]).round(3).reset_index().to_dict("records")
tab = base[base.mech_sa == 0].assign(dbin=lambda x: pd.cut(x.g_mean_deg, [0, 6, 12, 24, 48]), nbin=lambda x: x.n).groupby(["dbin", "nbin"], observed=True).ratio.median().unstack().round(3)
out["median_ratio_by_degree_n"] = {str(k): v for k, v in tab.to_dict("index").items()}
verdict = "undecided"
r = out["sa0"]
if r["median_ratio"] > .97 and r["median_ratio"] < 1.03 and r["share_within_10pct"] >= .9 and -0.53 <= out["slope_logsd_logn"]["est"] <= -0.47:
    verdict = "supported"
elif r["median_ratio"] < 0.9 or r["median_ratio"] > 1.1:
    verdict = "refuted"
out["H1_law_verdict"] = verdict
# correlated noise
key = ["gid", "design_p", "sigma", "mech_sa"]
a = d[d.rho == 0.0].set_index(key); b = d[d.rho == 0.5].set_index(key)
j = a[["sd", "cover_se_hc", "cover_se_cl", "width_se_hc"]].join(b[["sd", "cover_se_hc", "cover_se_cl", "width_se_hc"]], lsuffix="_0", rsuffix="_5", how="inner").reset_index()
j["infl"] = j.sd_5 / j.sd_0
j["se_ratio"] = j.width_se_hc_5 / j.sd_5 / 3.92  # mean nominal width / empirical SD (1 = HC SE estimates the SD correctly)
out["rho05"] = dict(n=len(j), median_inflation=float(j.infl.median()), inflation_ci=list(boot_ci(j.infl.values, j.gid.values)[1:]),
                    median_cover_hc_rho0=float(j.cover_se_hc_0.median()), median_cover_hc_rho5=float(j.cover_se_hc_5.median()),
                    median_cover_cl_rho5=float(j.cover_se_cl_5.median()), median_se_over_sd_rho5=float(j.se_ratio.median()),
                    by_kind=j.assign(kind=j.gid.str.split("|").str[0]).groupby("kind").infl.median().round(3).to_dict())
out["rho05"].update(mean_cover_hc_rho0=float(j.cover_se_hc_0.mean()), mean_cover_hc_rho5=float(j.cover_se_hc_5.mean()), mean_cover_cl_rho5=float(j.cover_se_cl_5.mean()),
                    mean_cover_hc_rho5_ci=list(boot_ci(j.cover_se_hc_5.values, j.gid.values, stat=np.mean)[1:]),
                    mean_cover_cl_rho5_ci=list(boot_ci(j.cover_se_cl_5.values, j.gid.values, stat=np.mean)[1:]),
                    mc_se_one_coverage=float(np.sqrt(.95 * .05 / d.R.median())))
out["rho05"]["dependence_matters"] = bool(out["rho05"]["median_inflation"] >= 1.10 or out["rho05"]["median_cover_hc_rho5"] < 0.92)
# count parametrisation: same tau-hat variance when the model is right? (compare OLS_lin_s vs OLS_lin_f is not right-model unless regular graphs)
save("h1.json", out)
d.to_csv(os.path.join(OUT, "h1_cells.csv"), index=False)
print(json.dumps(out, indent=1, default=float)[:6000])
