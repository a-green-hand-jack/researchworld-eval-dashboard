"""C3: mechanism x estimator map on E3 (+ H7 null mechanism). Rule: PREREG 'Map classes' (common.map_class)."""
from common import *

d = add_gid(map_class(load("e03")))
d["mech"] = mech_label(d)
d["real"] = d.graph_kind.isin(["egofb", "stanford3"])
d.to_csv(os.path.join(OUT, "e03_cells_classified.csv"), index=False)

out = {}
g = d.groupby(["mech", "mech_gamma", "estimator"])
tab = g.agg(n_cells=("relrmse", "size"), median_relrmse=("relrmse", "median"), median_rmse=("rmse", "median"), median_absbias=("bias", lambda x: x.abs().median()),
            share_works=("map_class", lambda x: (x == "works").mean()), share_fails=("map_class", lambda x: (x == "fails").mean()),
            share_accurate_prereg=("accurate_prereg", "mean"), median_sign_ok=("sign_ok", "median"), tau=("tau_true", "median")).reset_index()
tab["class_of_median"] = np.where((tab.median_relrmse <= .25) & (tab.median_sign_ok.fillna(1) >= .9), "works", np.where((tab.median_relrmse > .5) | (tab.median_sign_ok.fillna(1) < .75), "fails", "marginal"))
# bootstrap CI for the median relrmse over graph configurations (synthetic graphs only: 4-5 configs; real graphs reported separately)
rows = []
for (m, gm, e), s in d[~d.real].groupby(["mech", "mech_gamma", "estimator"]):
    med, lo, hi = boot_ci(s.relrmse.values, s.gid.values, B=500)
    rows.append(dict(mech=m, mech_gamma=gm, estimator=e, ci_lo=lo, ci_hi=hi, n_graph_configs=s.gid.nunique()))
tab = tab.merge(pd.DataFrame(rows), on=["mech", "mech_gamma", "estimator"], how="left")
tab.to_csv(os.path.join(OUT, "e03_map_table.csv"), index=False)
# overall by estimator: share of (mechanism, gamma) pairs where the median cell is 'works' / 'fails'
ov = tab.groupby("estimator").class_of_median.value_counts().unstack(fill_value=0)
out["class_counts_by_estimator"] = ov.to_dict("index")
# H7: null mechanism, regression vs DM
nl = d[(d.mech_kind == "null") & ~d.real]
if len(nl) == 0:
    save("c3_map.json", out); raise SystemExit("no null cells yet")
j = nl.pivot_table(index=["gid", "sigma"], columns="estimator", values=["bias", "bias_se", "sd"])
h7 = {}
for e in ("OLS_lin_f", "OLS_lin_s", "OLS_eng", "Oracle", "OLS_poly3"):
    if e in j["sd"]:
        r = (j["sd"][e] / j["sd"]["DM"])
        dh = nl.drop_duplicates("gid").set_index("gid").g_harm_deg
        pred = np.sqrt(1 + dh.reindex(r.index.get_level_values(0)).values)
        h7[e] = dict(n=len(r), median_sd_ratio_vs_DM=float(r.median()), median_pred_sqrt1pdH=float(np.median(pred)),
                     median_ratio_over_pred=float((r.values / pred).mean() if False else np.median(r.values / pred)),
                     share_unbiased_2se=float((j["bias"][e].abs() <= 2 * j["bias_se"][e]).mean()))
h7["DM_share_unbiased_2se"] = float((j["bias"]["DM"].abs() <= 2 * j["bias_se"]["DM"]).mean())
out["H7_null"] = h7
save("c3_map.json", out)
print(json.dumps(out, indent=1, default=float)[:4000])
print(tab.pivot_table(index=["mech", "mech_gamma"], columns="estimator", values="median_relrmse").round(2).to_string()[:6000])
