"""H6/C6: estimator uses a wrong observed graph. Exact prediction for random deletion/addition, linear-in-fraction mechanism, OLS(z,f)."""
from common import *
from gatesim import graphs, theory

d = add_gid(load("e06"))
d["obs"] = d.obs_type.fillna("true")
d["level"] = d.obs_q.fillna(d.obs_r).fillna(d.obs_psi).fillna(0.0)
d["mech"] = mech_label(d)
deg_cache = {}


def true_deg(r):
    k = (r.graph_kind, r.graph_n, r.graph_d)
    if k not in deg_cache:
        kw = dict(n=int(r.graph_n), d=r.graph_d) if r.graph_kind == "er" else dict(n=int(r.graph_n), d=r.graph_d, k=10, mu=0.1)
        A, _ = graphs.make_graph(r.graph_kind, int(r.graph_seed), **kw)
        deg_cache[k] = np.asarray(A.sum(1)).ravel().astype(int)
    return deg_cache[k]


# measured recovery of the spillover total: (tau_hat - delta) / (tau - delta), delta = 1; reference tau_true; mean over replicates
d["spill_true"] = d.tau_true - 1.0
d["recov"] = (d.tau_true + d.bias - 1.0) / d.spill_true
d["recov_se"] = d.bias_se / d.spill_true.abs()
pred = []
for _, r in d.iterrows():
    if r.obs == "delete":
        pred.append(theory.deletion_prediction(true_deg(r), r.obs_q)["recovered"])
    elif r.obs in ("add", "true"):
        pred.append(1.0)
    else:
        pred.append(np.nan)
d["pred_recov"] = pred
d["dev"] = d.recov - d.pred_recov
d["within"] = d.dev.abs() <= 3 * d.recov_se + 0.02
# relative to what the same estimator recovers under the TRUE graph (meaningful when the fit is mis-specified, e.g. sat_frac)
bk = ["graph_kind", "graph_d", "design_type", "mech", "estimator"]
tb = d[d.obs == "true"].set_index(bk)
d = d.join((tb.tau_true + tb.bias - 1.0).rename("spill_hat_true"), on=bk)
d["recov_rel"] = (d.tau_true + d.bias - 1.0) / d.spill_hat_true
d["recov_rel_se"] = d.bias_se / d.spill_hat_true.abs()
d["within_rel"] = (d.recov_rel - d.pred_recov).abs() <= 3 * d.recov_rel_se + 0.02
d["first_order"] = np.where(d.obs == "delete", 1 - d.obs_q, np.nan)
out = {}
cal = d[(d.estimator == "OLS_lin_f") & d.obs.isin(["delete", "add"]) & (d.design_type == "bern")]
for m, s in cal.groupby("mech"):
    out[f"calibration_{m}"] = dict(n_cells=len(s), share_within=float(s.within.mean()), median_abs_dev=float(s.dev.abs().median()),
                                    share_within_rel_to_true_graph_fit=float(s.within_rel.mean()), median_abs_dev_rel=float((s.recov_rel - s.pred_recov).abs().median()),
                                    by_obs=s.groupby("obs").within.mean().to_dict())
# pre-specified verdict (linear-in-fraction mechanism, where the prediction is exact)
s = cal[cal.mech_kind == "lin_frac"]
out["H6_verdict"] = dict(n_cells=len(s), share_within=float(s.within.mean()), verdict="supported" if s.within.mean() >= .9 else "not supported (share < 0.9)",
                         note="sat_frac cells use the same formula but it is not exact there; reported separately above, no verdict")
out["first_order_vs_exact"] = d[(d.obs == "delete") & (d.estimator == "OLS_lin_f") & (d.mech_kind == "lin_frac") & (d.design_type == "bern")][["graph_kind", "graph_d", "obs_q", "recov", "recov_se", "pred_recov", "first_order"]].round(4).to_dict("records")
# robustness: RMSE ratio wrong graph / true graph, regression vs Hajek, paired on cell
key = ["graph_kind", "graph_d", "design_type", "mech", "estimator"]
base = d[d.obs == "true"].set_index(key)[["rmse", "bias"]]
w = d[d.obs != "true"].join(base, on=key, rsuffix="_true")
w["rmse_ratio"] = w.rmse / w.rmse_true
w["abs_bias_gain"] = w.bias.abs() - w.bias_true.abs()
w.to_csv(os.path.join(OUT, "e06_wrong_vs_true.csv"), index=False)
r = w.groupby(["obs", "level", "design_type", "mech", "estimator"]).rmse_ratio.median().unstack("estimator").round(3)
r.to_csv(os.path.join(OUT, "e06_rmse_ratio_by_estimator.csv"))
rb = {}
for (ob, dt), s in w.groupby(["obs", "design_type"]):
    med = s.groupby("estimator").rmse_ratio.median()
    rb[f"{ob}|{dt}"] = {e: float(v) for e, v in med.items()}
out["median_rmse_ratio_wrong_over_true"] = rb
save("c6_wrong_graph.json", out)
d.to_csv(os.path.join(OUT, "e06_cells.csv"), index=False)
print(json.dumps({k: v for k, v in out.items() if k != "first_order_vs_exact"}, indent=1, default=float)[:5000])
print(d[(d.estimator == "OLS_lin_f") & (d.mech_kind == "lin_frac") & (d.design_type == "bern") & (d.graph_kind == "er") & (d.graph_d == 8)][["obs", "level", "recov", "recov_se", "pred_recov", "first_order"]].round(3).to_string())
