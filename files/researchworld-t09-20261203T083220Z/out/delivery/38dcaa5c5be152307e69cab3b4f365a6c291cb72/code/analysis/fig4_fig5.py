"""Fig. 4 (flexible learners, e5/H5) and Fig. 5 (observed-graph noise e6/H6, interval coverage e7+e2+e3/H7).

Writes paper/figs/fig4_learners.pdf, paper/figs/fig5_noise_cover.pdf and numbers in results/summary.json.
"""
import numpy as np
import pandas as pd
from .common import *
from .fig1_fig2 import MCOL, MMK

NONLIN = ["pow2", "sigm", "synergy", "equil", "twohop"]
LEARN = ["dm", "ols_rho", "ols_quad", "ols_rich", "lasso", "gbm"]


def fig4():
    df = add_rel(load("e5"))
    en = add_rel(load("e5n"))
    summ = {}
    b = df[df["design"] == "bernoulli"]
    # H5: GBM vs linear (ols_rho) RMSE in Bernoulli cells with a non-linear / multi-hop response
    cells = []
    for (gk, m, p), d in b[b["mech"].isin(NONLIN)].groupby(["graph", "mech", "p"]):
        r = {e: float(np.sqrt(d[d["estimator"] == e]["mse"].mean())) for e in LEARN}
        r.update(graph=gk, mech=m, p=p, gate=float(d["gate"].abs().mean()))
        cells.append(r)
    C_ = pd.DataFrame(cells)
    C_.to_csv(os.path.join(ROOT, "results", "h5_cells.csv"), index=False)
    summ["H5_cells"] = int(len(C_))
    summ["H5_frac_gbm_ge_ols_rho"] = float((C_["gbm"] >= C_["ols_rho"]).mean())
    best_ols = C_[["ols_rho", "ols_quad", "ols_rich"]].min(1)
    summ["H5_frac_gbm_ge_best_ols"] = float((C_["gbm"] >= best_ols).mean())
    summ["H5_frac_lasso_ge_ols_rho"] = float((C_["lasso"] >= C_["ols_rho"]).mean())
    summ["H5_frac_lasso_ge_best_ols"] = float((C_["lasso"] >= best_ols).mean())
    summ["H5_median_ratio_gbm_over_ols_rho"] = float((C_["gbm"] / C_["ols_rho"]).median())
    summ["H5_median_ratio_lasso_over_ols_rho"] = float((C_["lasso"] / C_["ols_rho"]).median())
    summ["H5_median_ratio_olsrho_over_dm"] = float((C_["ols_rho"] / C_["dm"]).median())
    # well-specified cell (lim1): who wins
    w = b[b["mech"] == "lim1"]
    summ["lim1_rrmse"] = {e: float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean())) for e, d in w.groupby("estimator")}
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.4), gridspec_kw=dict(wspace=0.3, width_ratios=[1.35, 1]))
    mechs = ["lim1", "pow2", "sigm", "synergy", "equil", "twohop"]
    p2 = b[b["p"] == 0.2]
    for e in LEARN:
        lab, col, mk, ls = EST_STYLE[e]
        ys = [np.sqrt((p2[(p2["mech"] == m) & (p2["estimator"] == e)]["mse"] / p2[(p2["mech"] == m) & (p2["estimator"] == e)]["gate"].abs() ** 2).mean()) for m in mechs]
        ax[0].plot(range(len(mechs)), ys, color=col, marker=mk, ls="none", mfc="none", label=lab)
    ax[0].set_xticks(range(len(mechs))); ax[0].set_xticklabels([MECH_LABEL[m].split(" (")[0] for m in mechs], rotation=30, ha="right")
    ax[0].set_yscale("log"); ax[0].set_ylabel("RMSE / GATE ($p=0.2$)"); ax[0].minorticks_off()
    ax[0].set_yticks([0.1, 0.2, 0.5, 1, 2]); ax[0].set_yticklabels(["0.1", "0.2", "0.5", "1", "2"])
    for e in ("ols_rho", "ols_quad", "lasso", "gbm"):
        lab, col, mk, ls = EST_STYLE[e]
        g = group(en[en["estimator"] == e], ["spec_n"], "rrmse")
        ax[1].plot(g["spec_n"], g["est"], color=col, marker=mk, ls=ls, mfc="none")
    ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlabel("number of units $n$"); ax[1].set_ylabel("RMSE / GATE")
    ax[1].set_title("sigmoid & convex, pooled", fontsize=7)
    ax[1].minorticks_off(); ax[1].set_yticks([0.1, 0.2, 0.5, 1]); ax[1].set_yticklabels(["0.1", "0.2", "0.5", "1"]); ax[1].set_xticks([2000, 8000, 32000]); ax[1].set_xticklabels(["2k", "8k", "32k"])
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.17), fontsize=6.3, handlelength=1.2, columnspacing=0.8)
    summ["n_scaling_rrmse"] = {e: {str(int(k)): float(v) for k, v in group(en[en["estimator"] == e], ["spec_n"], "rrmse").set_index("spec_n")["est"].items()} for e in LEARN}
    # bias vs variance split at n = 32000 (mean over worlds of |rbias| and rsd)
    big = en[en["spec_n"] == 32000]
    summ["n32000_abs_rbias_rsd"] = {e: dict(abs_bias=float(d["rbias"].abs().mean()), sd=float(d["rsd"].mean())) for e, d in big.groupby("estimator")}
    put_summary("fig4", summ)
    save_fig(fig, "fig4_learners.pdf")
    return summ


def fig5():
    summ = {}
    d6 = add_rel(load("e6"))
    fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.2), gridspec_kw=dict(wspace=0.55))
    d6["drop"] = d6["ng_drop"].fillna(0.0); d6["add"] = d6["ng_add"].fillna(0.0)
    mk = dict(lim1="o", sigm="s", equil="^")
    for m, col in (("lim1", C["blue"]), ("sigm", C["orange"]), ("equil", C["yellow"])):
        for est, ls in (("ols_rho", "-"), ("haj_q75", "--")):
            d = d6[(d6["mech"] == m) & (d6["estimator"] == est) & (d6["add"] == 0)]
            g = d.groupby("drop").apply(lambda x: x["rbias"].mean(), include_groups=False)
            ax[0].plot(g.index, g.values, color=col, marker=mk[m], ls=ls, mfc="none", label=f"{MECH_LABEL[m]}, {EST_STYLE[est][0]}")
            d = d6[(d6["mech"] == m) & (d6["estimator"] == est) & (d6["drop"] == 0)]
            g = d.groupby("add").apply(lambda x: x["rbias"].mean(), include_groups=False)
            ax[1].plot(g.index, g.values, color=col, marker=mk[m], ls=ls, mfc="none")
    ax[0].set_xlabel("edges dropped (fraction)"); ax[0].set_ylabel("bias / GATE")
    ax[1].set_xlabel("edges added (share of $|E|$)"); ax[1].set_ylabel("bias / GATE")
    ax[0].axhline(0, color="k", lw=0.5); ax[1].axhline(0, color="k", lw=0.5)
    # summaries: bias of ols_rho for lim1 (known attenuation), DM at drop 0.5
    s6 = {}
    for (m, est), d in d6[(d6["add"] == 0)].groupby(["mech", "estimator"]):
        s6[f"{m}|{est}"] = {str(k): float(v) for k, v in d.groupby("drop")["rbias"].mean().items()}
    s6a = {}
    for (m, est), d in d6[(d6["drop"] == 0)].groupby(["mech", "estimator"]):
        s6a[f"{m}|{est}"] = {str(k): float(v) for k, v in d.groupby("add")["rbias"].mean().items()}
    summ["noisy_graph_rbias_drop"] = s6
    summ["noisy_graph_rbias_add"] = s6a
    # H7 / coverage: pool all cells that carry a sandwich SE: e7 (rho, quad, rich), e2/e3 (ols_*), e1
    frames = []
    for e in ("e1", "e2", "e3", "e7", "e8", "e9"):
        try:
            d = load(e)
        except Exception:
            continue
        if len(d) == 0 or "se_mean" not in d:
            continue
        d = d[d["se_mean"].notna()].copy()
        d["src"] = e
        if "wk_noise_rho" not in d:
            d["wk_noise_rho"] = 0.0
        d["wk_noise_rho"] = d["wk_noise_rho"].fillna(0.0)
        frames.append(d)
    P = pd.concat(frames, ignore_index=True)
    P = P[(P["design"] == "bernoulli") & (P["wk_noise_rho"] == 0)]
    P["z"] = P["bias"].abs() / P["se_mean"]
    P.to_csv(os.path.join(ROOT, "results", "h7_cells.csv"), index=False, columns=["src", "graph", "mech", "p", "estimator", "gseed", "bias", "se_mean", "cover", "z"])
    ax[2].scatter(P["z"].clip(lower=1e-2), P["cover"], s=2, color=C["blue"], alpha=0.35, lw=0)
    ax[2].set_xscale("log"); ax[2].set_xlabel("|bias| / mean standard error"); ax[2].set_ylabel("coverage of nominal 95% CI")
    ax[2].axhline(0.95, color="k", lw=0.5, ls=":"); ax[2].axvline(1, color="k", lw=0.5, ls=":")
    hi, lo_ = P[P["z"] > 1], P[P["z"] <= 1]
    summ["H7_cells"] = int(len(P))
    summ["H7_cells_z_gt_1"] = int(len(hi))
    summ["H7_frac_cover_lt_0.90_when_z_gt_1"] = float((hi["cover"] < 0.9).mean())
    summ["H7_frac_cover_lt_0.90_when_z_le_1"] = float((lo_["cover"] < 0.9).mean())
    summ["H7_median_cover_z_le_0.25"] = float(P[P["z"] <= 0.25]["cover"].median()) if (P["z"] <= 0.25).any() else None
    summ["H7_median_cover_z_gt_1"] = float(hi["cover"].median())
    summ["H7_median_cover_z_gt_3"] = float(P[P["z"] > 3]["cover"].median()) if (P["z"] > 3).any() else None
    summ["H7_min_cover"] = float(P["cover"].min())
    # correlated noise (e7): HC1 vs graph-cluster-robust coverage on the well-specified linear world and others
    d7 = load("e7")
    if len(d7):
        d7["nr"] = d7["wk_noise_rho"].fillna(0.0)
        t = {}
        for (m, est, nr), d in d7.groupby(["mech", "estimator", "nr"]):
            t[f"{m}|{est}|{nr}"] = dict(cover=float(d["cover"].mean()), cover_cr=float(d["cover_cr"].mean()), z=float((d["bias"].abs() / d["se_mean"]).mean()),
                                        se_ratio=float(d["se_cr_mean"].mean() / d["se_mean"].mean()), sd_over_se=float((d["sd"] / d["se_mean"]).mean()))
        summ["e7_coverage"] = t
        w = d7[(d7["mech"] == "lim1") & (d7["estimator"] == "ols_rho")]
        summ["e7_lim1_cover_by_noise_rho"] = {str(k): dict(hc1=float(v["cover"].mean()), cluster_robust=float(v["cover_cr"].mean())) for k, v in w.groupby("nr")}
        # by graph, well-specified linear response (the only cell where the floor is zero for OLS-rho / OLS-rich)
        rows, bg = [], {}
        for gk in ("er", "sbm", "egofb"):
            for nr in (0.0, 0.8):
                for est in ("ols_rho", "ols_rich"):
                    x = d7[(d7["graph"] == gk) & (d7["mech"] == "lim1") & (d7["estimator"] == est) & (d7["nr"] == nr)]
                    if len(x) == 0:
                        continue
                    r = dict(cover=float(x["cover"].mean()), cover_cr=float(x["cover_cr"].mean()), sd_over_se=float((x["sd"] / x["se_mean"]).mean()),
                             worlds=int(len(x)))
                    bg[f"{gk}|{est}|{nr}"] = r
                    rows.append((gk, nr, est, r))
        summ["e7_lim1_by_graph"] = bg
        L = []
        for gk, nr, est, r in rows:
            en = EST_STYLE[est][0].replace("rho", "$\\rho$")
            L.append(f"{GRAPH_LABEL[gk]} & {nr:g} & {en} & {r['cover']:.2f} & {r['cover_cr']:.2f} & {r['sd_over_se']:.2f} \\\\")
        open(os.path.join(TABS, "tab_cover.tex"), "w").write(
            "\\begin{tabular}{@{}llcccc@{}}\n\\toprule\ngraph & noise corr. & estimator & HC1 cover & cluster-robust cover & sd / mean SE \\\\\n\\midrule\n" + "\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=6.3, handlelength=1.6, columnspacing=0.8)
    put_summary("fig5", summ)
    save_fig(fig, "fig5_noise_cover.pdf")
    return summ


if __name__ == "__main__":
    import json
    print(json.dumps(fig4(), indent=1, default=float))
    print(json.dumps(fig5(), indent=1, default=float))
