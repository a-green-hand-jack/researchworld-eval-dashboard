"""C7 / H3: do flexible learners beat the right-form linear model, or the Chin-linear fit when the linear form is wrong? (E7: 3 graphs x 2 designs x 6 mechanisms, R = 40)
Statistic (PREREG H3): mean over cells of log(RMSE_learner / RMSE_reference), percentile bootstrap over graph configurations (only 3 here: the interval is
the spread over graphs, and the per-graph means are listed); the replicate-level Monte-Carlo SE of a cell's RMSE (R = 40) is ~11%.
Arms: (i) lin_frac, null with reference OLS_lin_f (right form); (iii) the wrong-form mechanisms with reference Oracle (right features, linear);
(ii) the wrong-form mechanisms with reference OLS_lin_f (Chin-linear)."""
from common import *

d = add_gid(load("e07"))
d["mech"] = mech_label(d)
wide = d.pivot_table(index=["cell", "gid", "design_type", "mech"], columns="estimator", values="rmse").reset_index()
LEARNERS = [c for c in ("OLS_eng", "Ridge_eng", "GBM_eng", "RF_eng", "GBM_raw", "GCN", "SAGE", "DM") if c in wide]
RIGHT = wide.mech.str.startswith(("lin_frac", "null"))
arms = {"(i) right-form linear: lin_frac, null | ref OLS_lin_f": (wide[RIGHT], "OLS_lin_f"),
        "(iii) wrong-form mechanisms | ref Oracle": (wide[~RIGHT], "Oracle"),
        "(ii) wrong-form mechanisms | ref OLS_lin_f (Chin-linear)": (wide[~RIGHT], "OLS_lin_f")}
out = dict(n_cells=int(wide.cell.nunique()), arms={})
for arm, (w, ref) in arms.items():
    res = {}
    for l in LEARNERS:
        lr = np.log(w[l] / w[ref]).values
        m = np.isfinite(lr)
        mean, lo, hi = boot_ci(lr[m], w.gid.values[m], np.mean, B=2000)
        per_graph = {g: float(np.mean(lr[m][(w.gid.values[m] == g)])) for g in np.unique(w.gid.values[m])}
        res[l] = dict(mean_log_ratio=mean, ci=[lo, hi], n_cells=int(m.sum()), share_learner_better=float((lr[m] < 0).mean()),
                      per_graph_mean=per_graph, all_graphs_same_sign=bool(len({np.sign(v) for v in per_graph.values()}) == 1))
    out["arms"][arm] = res
# H3 verdicts as pre-registered: trees/GBM no better than the right-form linear model in arms (i), (iii); 'helps' in arm (ii) if the interval vs Chin-linear is < 0
tr = ("GBM_eng", "RF_eng", "GBM_raw")
v = {}
for arm in list(arms)[:2]:
    v[arm] = {l: ("supported (no better)" if out["arms"][arm][l]["ci"][0] > 0 else "not supported") for l in tr if l in out["arms"][arm]}
arm2 = list(arms)[2]
v[arm2] = {l: ("helps" if out["arms"][arm2][l]["ci"][1] < 0 else "does not help (interval includes 0 or is above)") for l in LEARNERS if l in out["arms"][arm2]}
out["H3_verdicts"] = v
# per mechanism median relative RMSE of each learner (cell-level; the table for the paper)
d = map_class(d)
tab = d.pivot_table(index="mech", columns="estimator", values="relrmse", aggfunc="median")
tab.to_csv(os.path.join(OUT, "e07_median_relrmse.csv"))
save("c7_learners.json", out)
print(json.dumps(out, indent=1, default=float)[:6000]); print(tab.round(2).to_string())
