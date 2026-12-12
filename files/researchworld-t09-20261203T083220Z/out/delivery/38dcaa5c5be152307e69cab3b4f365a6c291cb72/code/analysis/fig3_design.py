"""Fig. 3: design controls the floor and the variance (e4): treated fraction p and graph-cluster randomization (H3, H4).

Reads results/e4_*.jsonl; writes paper/figs/fig3_design.pdf, paper/tables/tab_cluster_h4.tex, numbers in results/summary.json.
"""
import numpy as np
import pandas as pd
from .common import *
from .fig1_fig2 import MECH2, MCOL, MMK

MECHS4 = ["pow2", "sigm", "synergy", "equil", "twohop"]


def absbias(d, by):
    d = d.assign(ab=d["rbias"].abs())
    return d.groupby(by)["ab"].mean()


def fig3():
    df = add_rel(load("e4"))
    df = df[df["estimator"] == "ols_rho"]
    bern = df[df["design"] == "bernoulli"]
    clus = df[df["design"] == "cluster"]
    fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.2), gridspec_kw=dict(wspace=0.5))
    summ = {}
    for m in MECHS4:
        d = bern[bern["mech"] == m]
        ab = absbias(d, ["p"])
        ax[0].plot(ab.index, ab.values, color=MCOL[m], marker=MMK[m], mfc="none", label=MECH_LABEL[m])
        g = group(d, ["p"], "rrmse")
        ax[1].plot(g["p"], g["est"], color=MCOL[m], marker=MMK[m], mfc="none")
    ax[0].set_xlabel("treated fraction $p$"); ax[0].set_ylabel("|bias| / GATE")
    ax[1].set_xlabel("treated fraction $p$"); ax[1].set_ylabel("RMSE / GATE"); ax[1].set_yscale("log"); ax[1].minorticks_off()
    ax[1].set_yticks([0.06, 0.1, 0.2, 0.4]); ax[1].set_yticklabels(["0.06", "0.1", "0.2", "0.4"])
    ax[0].set_title("Bernoulli: floor", fontsize=7); ax[1].set_title("Bernoulli: RMSE", fontsize=7)
    # cluster resolution: p = 0.2; Bernoulli reference at res "0"
    res_levels = [1.0, 4.0, 16.0, 64.0]
    for m in MECHS4:
        d = clus[(clus["mech"] == m) & (clus["p"] == 0.2)]
        b0 = absbias(bern[(bern["mech"] == m) & (bern["p"] == 0.2)], ["graph"]).mean()
        vals = [b0] + [absbias(d[d["res"] == r], ["graph"]).mean() for r in res_levels]
        ax[2].plot(range(5), vals, color=MCOL[m], marker=MMK[m], mfc="none")
    ax[2].set_xticks(range(5)); ax[2].set_xticklabels(["Bern.", "1", "4", "16", "64"])
    ax[2].set_xlabel("Louvain resolution ($p=0.2$)"); ax[2].set_ylabel("|bias| / GATE"); ax[2].set_title("Cluster: floor", fontsize=7)
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.03), fontsize=6.5, handlelength=1.5, columnspacing=1.0)
    save_fig(fig, "fig3_design.pdf")

    # --- H3: floor depends on p; at p = 1/2 the quadratic and synergy floors vanish --------------------------
    t = {}
    for m in MECHS4:
        ab = absbias(bern[bern["mech"] == m], ["p"])
        t[m] = {str(k): float(v) for k, v in ab.items()}
    summ["abs_rbias_by_p"] = t
    # --- H4: cluster vs Bernoulli floor per (graph, mech, p, res) cell where the Bernoulli floor is >= 0.05 GATE
    rows = []
    for (gk, m, p), d in bern.groupby(["graph", "mech", "p"]):
        if p not in (0.2, 0.5):
            continue
        b0 = d["rbias"].abs().mean()
        for res in res_levels:
            c = clus[(clus["graph"] == gk) & (clus["mech"] == m) & (clus["p"] == p) & (clus["res"] == res)]
            if len(c) == 0:
                continue
            c_rm = float(np.sqrt((c["mse"] / c["gate"].abs() ** 2).mean()))
            b_rm = float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean()))
            rows.append(dict(graph=gk, mech=m, p=p, res=res, bern_floor=b0, clus_floor=c["rbias"].abs().mean(),
                             bern_rrmse=b_rm, clus_rrmse=c_rm, within=float(c["cl_within"].mean()),
                             n_clusters=float(c["cl_n_clusters"].mean())))
    H = pd.DataFrame(rows)
    H["ratio"] = H["clus_floor"] / H["bern_floor"]
    H.to_csv(os.path.join(ROOT, "results", "h4_cluster_vs_bernoulli.csv"), index=False)
    sel = H[H["bern_floor"] >= 0.05]
    best = sel.loc[sel.groupby(["graph", "mech", "p"])["ratio"].idxmin()]
    summ["H4_cells_with_bernoulli_floor>=0.05"] = int(len(best))
    summ["H4_frac_cells_best_res_ratio<=0.5"] = float((best["ratio"] <= 0.5).mean())
    summ["H4_median_best_ratio"] = float(best["ratio"].median())
    summ["H4_median_ratio_by_res"] = {str(k): float(v) for k, v in sel.groupby("res")["ratio"].median().items()}
    summ["H4_frac_ratio<=0.5_by_res"] = {str(k): float((v <= 0.5).mean()) for k, v in sel.groupby("res")["ratio"]}
    # variance price: RMSE ratio at the best-floor resolution, and whether cluster RMSE beats Bernoulli RMSE
    summ["H4_rrmse_cluster_lt_bernoulli_frac"] = float((sel["clus_rrmse"] < sel["bern_rrmse"]).mean())
    summ["H4_median_rrmse_ratio_by_res"] = {str(k): float((v["clus_rrmse"] / v["bern_rrmse"]).median()) for k, v in sel.groupby("res")}
    summ["cluster_within_edge_frac_by_res"] = {str(k): float(v) for k, v in H.groupby("res")["within"].mean().items()}
    summ["cluster_n_clusters_by_res_sbm"] = {str(k): float(v) for k, v in H[H["graph"] == "sbm"].groupby("res")["n_clusters"].mean().items()}
    # comparison with Hajek and richer regressions under the cluster design (RMSE relative to GATE)
    full = add_rel(load("e4"))
    cl = full[(full["design"] == "cluster") & (full["p"] == 0.2) & (full["res"] == 16.0) & full["mech"].isin(MECHS4)]
    summ["cluster_res16_p0.2_rrmse"] = {est: float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean())) for est, d in cl.groupby("estimator")}
    bl = full[(full["design"] == "bernoulli") & (full["p"] == 0.2) & full["mech"].isin(MECHS4)]
    summ["bernoulli_p0.2_rrmse"] = {est: float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean())) for est, d in bl.groupby("estimator")}
    # table: cluster vs Bernoulli for ols_rho by mechanism (res = 16, p = 0.2), pooled over graphs
    # per-graph floor against p (m5: does the p-dependence differ by graph?)
    summ["abs_rbias_by_graph_mech_p"] = {g: {m: {str(k): float(v) for k, v in absbias(bern[(bern["graph"] == g) & (bern["mech"] == m)], ["p"]).items()}
                                            for m in MECHS4} for g in sorted(bern["graph"].unique())}
    fig3_pergraph(bern)
    put_summary("fig3", summ)
    return summ, H


GNAME = {"er": "Erd\u0151s--R\u00e9nyi", "sbm": "SBM", "egofb": "ego-Facebook", "stanford3": "Stanford3"}


def fig3_pergraph(bern):
    graphs = [g for g in ["er", "sbm", "egofb", "stanford3"] if g in set(bern["graph"])]
    fig, ax = plt.subplots(1, len(graphs), figsize=(5.5, 1.9), sharey=True, gridspec_kw=dict(wspace=0.08))
    for a, g in zip(ax, graphs):
        for m in MECHS4:
            d = bern[(bern["graph"] == g) & (bern["mech"] == m)]
            ab = absbias(d, ["p"])
            a.plot(ab.index, ab.values, color=MCOL[m], marker=MMK[m], mfc="none", ms=3, label=MECH_LABEL[m])
        a.set_title(f"{GNAME[g]} ({d['seed'].nunique()} worlds)", fontsize=6.5); a.set_xlabel("treated fraction $p$")
    ax[0].set_ylabel("|bias| / GATE")
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=6.5, handlelength=1.5, columnspacing=1.0)
    save_fig(fig, "fig3_pergraph.pdf")


if __name__ == "__main__":
    import json
    s, H = fig3()
    print(json.dumps(s, indent=1, default=float))
