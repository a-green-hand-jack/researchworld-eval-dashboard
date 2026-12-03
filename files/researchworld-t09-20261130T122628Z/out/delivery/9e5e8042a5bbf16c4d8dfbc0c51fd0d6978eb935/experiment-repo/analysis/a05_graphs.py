"""H5/C5: graph structure, hubs, real graphs (E5 + E5b)."""
from common import *

d = add_gid(map_class(load("e05")))
d["mech"] = mech_label(d)
d["graph"] = d.graph_kind + "-d" + d.g_mean_deg.round().astype(int).astype(str)
out = {}
# (1) matched BA vs ER vs WS vs SBM: median relrmse by graph, design, estimator over mechanisms (Bernoulli)
t = d[d.design_type == "bern"].pivot_table(index=["mech", "estimator"], columns="graph", values="relrmse")
t.round(3).to_csv(os.path.join(OUT, "e05_relrmse_by_graph.csv"))
# paired BA-vs-ER log ratio of RMSE at matched mean degree (m=5 <-> d=10, m=22 <-> d=44)
pairs = [("ba-d10", "er-d10"), ("ba-d44", "er-d44")]
rows = []
for a, b in pairs:
    x = d[(d.graph == a)].set_index(["design_type", "design_clustering" if "design_clustering" in d else "design_type", "mech", "estimator"]) if False else None
for dt in d.design_type.unique():
    for a, b in pairs:
        A_ = d[(d.graph == a) & (d.design_type == dt)].set_index(["mech", "estimator"])
        B_ = d[(d.graph == b) & (d.design_type == dt)].set_index(["mech", "estimator"])
        j = A_[["rmse", "sd", "bias", "relrmse"]].join(B_[["rmse", "sd", "bias", "relrmse"]], lsuffix="_ba", rsuffix="_er").reset_index()
        j["log_rmse_ratio"] = np.log(j.rmse_ba / j.rmse_er)
        j["log_sd_ratio"] = np.log(j.sd_ba / j.sd_er)
        j["pair"] = a + "/" + b; j["design"] = dt
        rows.append(j)
J = pd.concat(rows)
J.to_csv(os.path.join(OUT, "e05_ba_vs_er.csv"), index=False)
out["ba_vs_er_median_log_ratio"] = J.groupby(["design", "pair", "estimator"]).agg(log_rmse=("log_rmse_ratio", "median"), log_sd=("log_sd_ratio", "median")).round(3).reset_index().to_dict("records")
# (2) real graphs vs synthetic: same mechanisms/estimators, Bernoulli; Spearman of relrmse across (mech, estimator) with synthetic graphs
real = d[d.graph_kind.isin(["egofb", "stanford3"]) & (d.design_type == "bern")]
syn = d[~d.graph_kind.isin(["egofb", "stanford3"]) & (d.design_type == "bern")]
sm = syn.groupby(["mech", "estimator"]).relrmse.median()
cmp = {}
for gk, r in real.groupby("graph_kind"):
    rr = r.set_index(["mech", "estimator"]).relrmse
    jj = pd.concat([rr.rename("real"), sm.rename("syn")], axis=1).dropna()
    from scipy.stats import spearmanr
    cls = lambda v: np.where(v <= .25, "works", np.where(v > .5, "fails", "marginal"))
    cmp[gk] = dict(n=len(jj), spearman=float(spearmanr(jj.real, jj.syn)[0]), same_class=float((cls(jj.real) == cls(jj.syn)).mean()),
                   median_abs_log_ratio=float(np.median(np.abs(np.log(jj.real / jj.syn)))),
                   by_estimator={e: float(np.median(np.log(g.real / g.syn))) for e, g in jj.groupby(level="estimator")})
out["real_vs_synthetic"] = cmp
# graph statistics table
gs = d.drop_duplicates("graph")[["graph", "graph_kind", "g_edges", "g_mean_deg", "g_harm_deg", "g_max_deg", "g_min_deg", "g_clustering", "n"]]
gs.to_csv(os.path.join(OUT, "graph_stats_e05.csv"), index=False)
# (3) hubs (E5b)
h = load("e05b")
h["mech"] = mech_label(h)
h["graph"] = h.graph_kind + "-d" + h.mean_deg.groupby(h.cell).transform("mean").round().astype(int).astype(str)
top = h[h.deg_group == "top5"].copy()
top["enr_sqbias"] = top.sqbias_share / top.pop_share
top["enr_var"] = top.var_share / top.pop_share
top["family"] = top.graph_kind.map(lambda k: "real" if k in ("egofb", "stanford3") else k)
top.to_csv(os.path.join(OUT, "e05b_top5_enrichment.csv"), index=False)
hub = top[top.design_type == "bern"].groupby(["family", "estimator"]).agg(
    median_enr_var=("enr_var", "median"), median_enr_sqbias=("enr_sqbias", "median"), n_cells=("enr_var", "size")).round(3)
out["hub_enrichment_bern"] = {f"{k[0]}|{k[1]}": v for k, v in hub.to_dict("index").items()}
# pre-specified rule: top-5% share of squared bias/variance exceeds population share by >= 1.5 in BA and real graphs, and not in ER
rule = {}
for est in ("OLS_lin_f", "OLS_lin_s", "OLS_eng", "Oracle"):
    s = top[(top.design_type == "bern") & (top.estimator == est)]
    r = {}
    for fam in ("ba", "real", "er"):
        sub = s[s.family == fam]
        # variance enrichment over all mechanisms (variance share does not depend on the mechanism); bias over mechanisms with a non-negligible bias
        vb = sub.drop_duplicates(["graph", "mech_kind"]).enr_var
        sb = sub[sub.net_bias.abs() > 0.05].enr_sqbias
        r[fam] = dict(median_enr_var=float(vb.median()), median_enr_sqbias=float(sb.median()) if len(sb) else None, n_bias_cells=int(len(sb)))
    r["supported_var"] = bool(r["ba"]["median_enr_var"] >= 1.5 and r["real"]["median_enr_var"] >= 1.5 and r["er"]["median_enr_var"] < 1.5)
    r["supported_bias"] = bool(all((r[f]["median_enr_sqbias"] or 0) >= 1.5 for f in ("ba", "real")) and (r["er"]["median_enr_sqbias"] or 0) < 1.5)
    rule[est] = r
out["H5_hub_rule"] = rule
save("c5_graphs.json", out)
print(json.dumps(out, indent=1, default=float)[:6000])
