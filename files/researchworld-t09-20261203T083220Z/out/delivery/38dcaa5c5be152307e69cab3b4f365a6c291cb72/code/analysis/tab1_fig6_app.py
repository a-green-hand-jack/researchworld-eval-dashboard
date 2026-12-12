"""Table 1 (map of mechanisms x graphs, e2), Fig. 6 (predicted vs observed RMSE), appendix figures for e8 (interference strength)
and e9 (degree-correlated baseline).

Writes paper/tables/tab1_map.tex, paper/tables/tab_app_map_full.tex, paper/figs/fig6_pred.pdf, paper/figs/figA_strength_degbase.pdf and
numbers in results/summary.json.
"""
import numpy as np
import pandas as pd
from .common import *
from .fig1_fig2 import MCOL, MMK

EST_T1 = ["dm", "haj_q75", "ols_rho", "ols_2hop", "ols_quad", "ols_rich"]
MECHS = ["lim1", "count", "pow2", "pow05", "sigm", "synergy", "twohop", "equil"]
GR = ["er", "sbm", "ba", "ws", "egofb", "stanford3"]


def rr(d):
    return float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean()))


def tab1():
    df = add_rel(load("e2"))
    summ = {"worlds_per_graph": {g: int(len(df[df["graph"] == g][["gseed", "seed"]].drop_duplicates())) for g in GR}}
    lines = []
    for p in (0.5, 0.2):
        d = df[df["p"] == p]
        lines.append(f"\\multicolumn{{{len(EST_T1)+1}}}{{l}}{{\\emph{{treated fraction $p={p}$}}}}\\\\")
        for m in MECHS:
            cells = []
            vals = {}
            for e in EST_T1:
                x = [rr(d[(d["mech"] == m) & (d["estimator"] == e) & (d["graph"] == g)]) for g in GR]
                x = np.array(x)
                vals[e] = x
                cells.append(x)
            med = {e: float(np.median(vals[e])) for e in EST_T1}
            best = min(med, key=med.get)
            row = [MECH_LABEL[m]]
            for e in EST_T1:
                s = f"{med[e]:.2f}\\,{{\\scriptsize[{vals[e].min():.2f}, {vals[e].max():.2f}]}}"
                row.append(f"\\textbf{{{s}}}" if e == best else s)
            lines.append(" & ".join(row) + " \\\\")
            summ[f"p{p}|{m}"] = dict(median=med, best=best, **{e + "_range": [float(vals[e].min()), float(vals[e].max())] for e in EST_T1})
        lines.append("\\midrule" if p == 0.5 else "")
    head = " & ".join(["mechanism"] + [EST_STYLE[e][0].replace("rho", "$\\rho$").replace("q=", "$q{=}$") for e in EST_T1])
    tex = ("\\begin{tabular}{l" + "c" * len(EST_T1) + "}\n\\toprule\n" + head + " \\\\\n\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    open(os.path.join(TABS, "tab1_map.tex"), "w").write(tex)
    # full table: one row per (p, mechanism, graph) for the same estimators
    L = []
    for p in (0.5, 0.2):
        for m in MECHS:
            for g in GR:
                d = df[(df["p"] == p) & (df["mech"] == m) & (df["graph"] == g)]
                row = [f"{p}", MECH_LABEL[m], GRAPH_LABEL[g]]
                for e in EST_T1:
                    x = group(d[d["estimator"] == e], ["estimator"], "rrmse").iloc[0]
                    row.append(f"{x['est']:.2f} ({x['lo']:.2f}--{x['hi']:.2f})" if x["worlds"] > 1 else f"{x['est']:.2f}")
                L.append(" & ".join(row) + " \\\\")
    head = " & ".join(["$p$", "mechanism", "graph"] + [EST_STYLE[e][0].replace("rho", "$\\rho$").replace("q=", "$q{=}$") for e in EST_T1])
    open(os.path.join(TABS, "tab_app_map_full.tex"), "w").write(
        "\\begin{longtable}{lll" + "c" * len(EST_T1) + "}\n\\toprule\n" + head + " \\\\\n\\midrule\n\\endhead\n" + "\n".join(L) + "\n\\bottomrule\n\\end{longtable}\n")
    # how often is a regression estimator the best in a (p, mech, graph) cell, and how often does it beat DM
    wins = {e: 0 for e in EST_T1}
    ncell = 0
    beat_dm, beat_haj = {}, {}
    for (p, m, g), d in df.groupby(["p", "mech", "graph"]):
        r = {e: rr(d[d["estimator"] == e]) for e in EST_T1}
        wins[min(r, key=r.get)] += 1
        ncell += 1
        for e in ("ols_rho", "ols_quad", "ols_rich"):
            beat_dm.setdefault(e, []).append(r[e] < r["dm"])
            beat_haj.setdefault(e, []).append(r[e] < r["haj_q75"])
    summ["cells"] = ncell
    summ["wins"] = wins
    summ["frac_beats_dm"] = {e: float(np.mean(v)) for e, v in beat_dm.items()}
    summ["frac_beats_haj"] = {e: float(np.mean(v)) for e, v in beat_haj.items()}
    # headline: ols_rho rRMSE over all cells
    o = df[df["estimator"] == "ols_rho"]
    cell = o.groupby(["p", "mech", "graph"]).apply(rr, include_groups=False)
    summ["ols_rho_cell_rrmse_quantiles"] = {q: float(cell.quantile(q)) for q in (0.0, 0.25, 0.5, 0.75, 1.0)}
    dmc = df[df["estimator"] == "dm"].groupby(["p", "mech", "graph"]).apply(rr, include_groups=False)
    summ["dm_cell_rrmse_quantiles"] = {q: float(dmc.quantile(q)) for q in (0.0, 0.25, 0.5, 0.75, 1.0)}
    # ols_rho worst cells
    summ["ols_rho_worst_cells"] = [dict(p=k[0], mech=k[1], graph=k[2], rrmse=float(v)) for k, v in cell.sort_values(ascending=False).head(6).items()]
    # graph-level effect for ols_rho: median rrmse by graph at p = 0.5 and 0.2, one-hop mechanisms
    summ["ols_rho_median_rrmse_by_graph"] = {g: float(cell.xs(g, level="graph").median()) for g in GR}
    put_summary("tab1", summ)
    return summ


def fig6():
    frames = []
    for e in ("e1", "e2", "e3", "e8", "e9"):
        d = load(e)
        d = d[d["th_rmse_pred"].notna() & (d["design"] == "bernoulli")].copy()
        d["src"] = e
        frames.append(d)
    P = pd.concat(frames, ignore_index=True)
    P["ratio"] = P["rmse"] / P["th_rmse_pred"]
    summ = dict(cells=int(len(P)), median_ratio=float(P["ratio"].median()), q05=float(P["ratio"].quantile(0.05)), q95=float(P["ratio"].quantile(0.95)),
                frac_within_10pct=float((P["ratio"].sub(1).abs() <= 0.1).mean()), frac_within_25pct=float((P["ratio"].sub(1).abs() <= 0.25).mean()))
    # same, but pooled over worlds per (experiment, config): geometric-mean log ratio
    summ["spearman"] = float(P[["rmse", "th_rmse_pred"]].corr(method="spearman").iloc[0, 1])
    # naive predictor that ignores the floor: sandwich SE alone
    Q = P[P["se_mean"].notna()]
    summ["se_only_median_ratio"] = float((Q["rmse"] / Q["se_mean"]).median())
    summ["se_only_frac_within_25pct"] = float(((Q["rmse"] / Q["se_mean"]).sub(1).abs() <= 0.25).mean())
    summ["se_only_frac_underestimates_by_gt_2x"] = float((Q["rmse"] / Q["se_mean"] > 2).mean())
    fig, ax = plt.subplots(1, 1, figsize=(2.7, 2.2))
    cols = dict(ols_rho=C["blue"], ols_cnt=C["aqua"], ols_quad=C["magenta"])
    for est, d in P.groupby("estimator"):
        ax.scatter(d["th_rmse_pred"], d["rmse"], s=3, color=cols.get(est, C["gray"]), alpha=0.4, lw=0, label=EST_STYLE[est][0])
    lim = [P["rmse"].min() * 0.8, P["rmse"].max() * 1.2]
    ax.plot(lim, lim, "k-", lw=0.6)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("predicted RMSE $\\sqrt{\\mathrm{floor}^2+\\mathrm{var}}$"); ax.set_ylabel("Monte-Carlo RMSE")
    ax.legend(frameon=False, markerscale=3, loc="upper left")
    put_summary("fig6", summ)
    save_fig(fig, "fig6_pred.pdf")
    return summ


def figA():
    d8 = add_rel(load("e8"))
    d9 = add_rel(load("e9"))
    summ = {}
    fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.2), gridspec_kw=dict(wspace=0.45))
    # (a) interference strength gamma: relative RMSE of ols_rho and DM
    for m, col in (("lim1", C["blue"]), ("sigm", C["orange"]), ("pow2", C["aqua"])):
        for est, ls, mk in (("ols_rho", "-", "o"), ("dm", ":", "s")):
            d = d8[(d8["mech"] == m) & (d8["estimator"] == est) & d8["wk_gamma"].notna()]
            g = d.groupby("wk_gamma").apply(rr, include_groups=False)
            ax[0].plot(g.index, g.values, color=col, ls=ls, marker=mk, mfc="none", label=f"{MECH_LABEL[m].split(' (')[0]}, {EST_STYLE[est][0]}")
    ax[0].set_xlabel("spillover strength $\\gamma$"); ax[0].set_ylabel("RMSE / GATE"); ax[0].set_yscale("log")
    # (b) equilibrium strength
    for est in ("dm", "ols_rho", "ols_quad", "ols_rich"):
        d = d8[(d8["mech"] == "equil") & (d8["estimator"] == est) & d8["wk_equil"].notna()]
        g = d.groupby("wk_equil").apply(rr, include_groups=False)
        ax[1].plot(g.index, g.values, color=EST_STYLE[est][1], marker=EST_STYLE[est][2], mfc="none")
    ax[1].set_xlabel("feedback strength (equilibrium)"); ax[1].set_ylabel("RMSE / GATE"); ax[1].set_yscale("log")
    # (c) degree-correlated baseline: |rbias| of OLS-quad and OLS-rich, pow2, p=0.2
    for est in ("ols_rho", "ols_quad", "ols_rich"):
        for m, ls in (("lim1", "-"), ("pow2", "--")):
            d = d9[(d9["mech"] == m) & (d9["estimator"] == est) & (d9["p"] == 0.2)]
            g = d.groupby("wk_base_deg").apply(lambda x: x["rbias"].abs().mean(), include_groups=False)
            ax[2].plot(g.index, g.values, color=EST_STYLE[est][1], marker=EST_STYLE[est][2], ls=ls, mfc="none")
    ax[2].set_xlabel("degree loading of baseline"); ax[2].set_ylabel("|bias| / GATE ($p=0.2$)")
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.02), fontsize=6.3, handlelength=1.6)
    save_fig(fig, "figA_strength_degbase.pdf")
    t = {}
    for (m, p, est, bd), d in d9.groupby(["mech", "p", "estimator", "wk_base_deg"]):
        t[f"{m}|{p}|{est}|{bd}"] = dict(abs_rbias=float(d["rbias"].abs().mean()), rrmse=rr(d), floor=float(d["th_floor"].abs().mean() / d["gate"].abs().mean()) if d["th_floor"].notna().any() else None)
    summ["e9"] = t
    s8 = {}
    for (m, est, gm), d in d8[d8["wk_gamma"].notna()].groupby(["mech", "estimator", "wk_gamma"]):
        s8[f"{m}|{est}|{gm}"] = rr(d)
    summ["e8_gamma_rrmse"] = s8
    s8b = {}
    for (est, eq), d in d8[(d8["mech"] == "equil") & d8["wk_equil"].notna()].groupby(["estimator", "wk_equil"]):
        s8b[f"{est}|{eq}"] = rr(d)
    summ["e8_equil_rrmse"] = s8b
    put_summary("figA", summ)
    return summ


if __name__ == "__main__":
    import json
    for f in (tab1, fig6, figA):
        print(json.dumps(f(), indent=1, default=float)[:3000])
