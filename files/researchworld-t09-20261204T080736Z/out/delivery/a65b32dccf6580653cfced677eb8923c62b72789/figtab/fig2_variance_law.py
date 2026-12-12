"""Fig. 2 (C1): sqrt(n * Var) / sigma_eff of the regression estimator against the finite-d variance law.

Input: experiment-repo results/summary/c1_cells.csv (one row per graph instance x cell, R = 300 repetitions per
row, instances gseed 0..3). Rows used: estimator reg_frac, outcomes lin0 (iid noise, alpha_sd = 0) and, in the
SBM column, lin1 (baselines aligned with the communities). Per (graph, n, nominal mean degree, p, outcome) the
instances are averaged: points = mean of sqrt(emp_nVar / sigma_eff^2); line = mean of sqrt(L_law), the finite-d
law with each instance's realised degrees; bars = MC SE of that mean (instance SEs from the file, delta method
for the square root). sigma_eff^2 = law_nVar / L_law (from the file).
Bottom strip (departure from the law): c1_departure_cells.csv, grid e1c_departure (n = 4000, mean degree 10, p in
{0.3, 0.5}, alpha_sd = 0, 4 instances x R = 300 per cell). One point = mean over the 8 cells (p x instance) of
r = sqrt(emp_nVar / law_nVar) for one graph and one outcome form; bars = MC SE of the mean (r_rmse_se from the file).
The law is the Bernoulli-form sigma^2 L on the realised design draws; r = 1 is agreement; the band is the rule's 10%.
Usage: python fig2_variance_law.py C1_CELLS_CSV C1_DEPARTURE_CELLS_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter

sys.path.insert(0, os.path.dirname(__file__))
import pool as poolmod
import style

NEED = ["sweep", "graph", "n", "mean_deg", "p", "gseed", "estimator", "outcome", "R", "emp_nVar", "law_nVar",
        "L_law", "ratio_mc_se", "ratio"]
PCOL = {0.1: "#0072B2", 0.3: "#009E73", 0.5: "#D55E00"}


def pooled(d):
    """Average the instances of each cell: one row per (sweep, graph, n, p, outcome, nominal degree)."""
    d = d.copy()
    sig2 = d.law_nVar / d.L_law
    d["y"] = np.sqrt(d.emp_nVar / sig2)
    d["y_se"] = d.ratio_mc_se * d.emp_nVar / d.ratio / sig2 / (2 * d.y)   # MC SE of emp_nVar/sigma_eff^2, delta method
    d["line"] = np.sqrt(d.L_law)
    d["deg_key"] = np.round(np.log2(d.mean_deg)).astype(int)            # instances differ slightly in realised degree
    g = d.groupby(["sweep", "graph", "n", "p", "outcome", "deg_key"])
    return g.agg(mean_deg=("mean_deg", "mean"), y=("y", "mean"), line=("line", "mean"), k=("y", "size"),
                 R=("R", "first"), y_se=("y_se", lambda s: np.sqrt((s ** 2).sum()) / len(s))).reset_index()


DEP_NEED = ["grid", "graph", "design", "p", "outcome", "form", "estimator", "R", "r_rmse", "r_rmse_se", "holds",
            "row_type", "departure_type"]
# (label, departure_type, design, estimators drawn); estimator = the one matching the outcome's feature unless the
# category is the feature mismatch
STRIP = [("non-linear\n$g$", "nonlinear_g", "bern"), ("heterog.\nbaselines", "baseline_heterogeneity", "bern"),
         ("block\nbaselines", "baseline_blocks", "bern"), ("cluster", "cluster_design", "cluster"),
         ("saturation", "saturation_design", "sat"), ("cluster,\nnon-lin. $g$", "cluster_design+nonlinear_g", "cluster"),
         ("satur.,\nnon-lin. $g$", "saturation_design+nonlinear_g", "sat"),
         ("cluster,\nblock bsl.", "cluster_design+baseline_blocks", "cluster"),
         ("satur.,\nblock bsl.", "saturation_design+baseline_blocks", "sat")]
FCOL = {"lin0": "#7F7F7F", "cnt0": "#7F7F7F", "lin1": "#000000", "quad0": "#0072B2", "sat0": "#D55E00",
        "thresh0": "#CC79A7"}
FLAB = {"lin0": "linear", "lin1": "linear + baselines", "quad0": "quadratic", "sat0": "saturating", "thresh0": "step"}
GMARK = {"ER": "o", "BA": "s", "SBM": "^"}
LEG2 = [Line2D([], [], color=FCOL[o], marker="o", ls="", ms=3.2, label=FLAB[o]) for o in ("lin0", "lin1", "quad0", "sat0", "thresh0")]
LEG2 += [Line2D([], [], color="0.3", marker=m, ls="", ms=3.2, label=g) for g, m in GMARK.items()]


def strip(ax, dep):
    dep = dep[(dep.grid == "e1c_departure") & (dep.row_type == "departure") & (dep.estimator == "reg_frac")]
    poolmod.complete(dep, DEP_NEED, "c1_departure_cells.csv")
    pts = []
    for i, (lab, dt, ds) in enumerate(STRIP):
        q = dep[(dep.departure_type == dt) & (dep.design == ds) & (dep.estimator == "reg_frac")]
        for (gr, oc), z in q.groupby(["graph", "outcome"]):
            pts.append(dict(i=i, graph=gr, outcome=oc, r=z.r_rmse.mean(), se=np.sqrt((z.r_rmse_se ** 2).sum()) / len(z),
                            lo=z.r_rmse.min(), hi=z.r_rmse.max(), k=len(z), holds=float(z.holds.mean())))
    P = pd.DataFrame(pts)
    ocs = [o for o in FCOL if o in set(P.outcome)]
    for (i, oc, gr), z in P.groupby(["i", "outcome", "graph"]):
        dx = (list(GMARK).index(gr) - 1) * 0.12 + (ocs.index(oc) - (len(ocs) - 1) / 2) * 0.035
        ax.errorbar(i + dx, z.r, yerr=z.se, fmt=GMARK[gr], color=FCOL[oc], ms=3.2, lw=0.8)
    ax.axhspan(0.9, 1.1, color="0.9", zorder=0, lw=0)
    ax.axhline(1, color="0.5", lw=0.6, zorder=0)
    ax.axvline(2.5, color="0.7", lw=0.5, ls=":")
    ax.axvline(4.5, color="0.7", lw=0.5, ls=":")
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator([1, 2, 4]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xticks(range(len(STRIP)))
    ax.set_xticklabels([l for l, _, _ in STRIP])
    ax.set_xlim(-0.5, len(STRIP) - 0.5)
    ax.set_ylabel(r"$\sqrt{\mathrm{emp}/\mathrm{law}}$")
    for x, t in ((1, "Bernoulli design"), (3.5, "cluster / saturation,\nlinear $g$ (verif.)"), (6.5, "cluster / saturation\n+ a departure")):
        ax.text(x, 1.03, t, transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=7)
    ax.set_ylim(0.8, 7)
    ax.legend(handles=LEG2, loc="upper left", ncol=2, frameon=False, fontsize=7, columnspacing=0.8, handletextpad=0.2,
              borderaxespad=0.1, labelspacing=0.2, bbox_to_anchor=(0.0, 1.0))
    return P, ocs


def main():
    src, dsrc, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    dep = pd.read_csv(dsrc)
    poolmod.need(dep, DEP_NEED, dsrc)
    d = pd.read_csv(src)
    miss = [c for c in NEED if c not in d.columns]
    if miss:
        raise SystemExit(f"{src}: missing columns {miss}")
    d = d[d.estimator == "reg_frac"]
    pool = pooled(d)
    style.apply()
    cols = [("ER", "lin0", "ER, iid noise\n(verification)"), ("BA", "lin0", "BA, iid noise\n(verification)"),
            ("SBM", "lin1", "SBM, community-aligned\nbaselines (departure)")]
    fig = plt.figure(figsize=(style.width(), 5.3), constrained_layout=True)
    gs = fig.add_gridspec(3, 3, height_ratios=[1, 1, 1.15])
    axes = np.array([[fig.add_subplot(gs[i, j]) for j in range(3)] for i in range(2)])
    for i in range(2):
        for j in (1, 2):
            axes[i, j].sharey(axes[i, 0])
    for j, (gr, oc, title) in enumerate(cols):
        for i, sw in enumerate(["deg", "n_fixed_deg"]):
            ax = axes[i, j]
            x = "mean_deg" if sw == "deg" else "n"
            for p, c in PCOL.items():
                sel = (pool.graph == gr) & (pool.sweep == sw) & (pool.p == p)
                q = pool[sel & (pool.outcome == oc)].sort_values(x)
                if q.empty:
                    continue
                ax.plot(q[x], q.line, color=c, lw=1.2)
                ax.errorbar(q[x], q.y, yerr=q.y_se, fmt="o", color=c, ms=3.2, lw=0.8)
            ax.set_xscale("log", base=2)
            ax.set_yscale("log")
            if sw != "deg":
                ax.xaxis.set_major_locator(FixedLocator([1000, 4000, 16000]))
                ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:g}k"))
            else:
                ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            ax.xaxis.set_minor_formatter(NullFormatter())
            ax.yaxis.set_major_locator(FixedLocator([4, 6, 10, 20, 40, 80]))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            ax.yaxis.set_minor_formatter(NullFormatter())
            ax.set_xlabel("mean degree" if sw == "deg" else "n (mean degree 10)")
            if i == 0:
                ax.set_title(title)
            if j == 0:
                ax.set_ylabel(r"$\sqrt{n\,\mathrm{Var}}/\sigma_{\mathrm{eff}}$")
    h = [Line2D([], [], color=c, marker="o", ms=3.2, label=f"p = {p:g}") for p, c in PCOL.items()]
    h += [Line2D([], [], color="k", lw=1.2, label=r"law $\sqrt{L}$"),
          Line2D([], [], color="k", marker="o", ls="", ms=3.2, label="simulation")]
    ax3 = fig.add_subplot(gs[2, :])
    P, ocs = strip(ax3, dep)
    fig.legend(handles=h, loc="outside lower center", ncol=5, columnspacing=0.9, handletextpad=0.3)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, "fig2_variance_law.pdf"))
    try:
        rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12", "HEAD"],
                                      text=True).strip()
    except (subprocess.CalledProcessError, OSError):
        rev = "unknown"
    meta = {"strip": {"input": os.path.basename(dsrc), "grid": "e1c_departure", "n": 4000, "p": [0.3, 0.5],
                      "cells_per_point": int(P.k.max()), "points": int(len(P)),
                      "r_by_category": {STRIP[i][0].replace("\n", " "): [round(float(q.r.min()), 2), round(float(q.r.max()), 2)]
                                        for i, q in P.groupby("i")},
                      "share_cells_holding_rule_by_category": {STRIP[i][0].replace("\n", " "): round(float((q.holds * q.k).sum() / q.k.sum()), 2)
                                                               for i, q in P.groupby("i")}},
            "input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/fig2_variance_law.py", "estimator": "reg_frac (pooled OLS on 1, z, fraction exposure)",
            "outcomes": "lin0 (alpha_sd=0, iid noise); lin1 in the SBM column", "design": "bernoulli",
            "graphs": sorted(d.graph.unique().tolist()), "p": sorted(PCOL),
            "instances_per_point": int(pool.k.max()), "R_per_instance": int(pool.R.iloc[0]),
            "n_row1": sorted(d[d.sweep == "deg"].n.unique().tolist()),
            "n_row2": sorted(d[d.sweep == "n_fixed_deg"].n.unique().tolist()), "points": int(len(pool)),
            "y": "sqrt(emp_nVar/sigma_eff^2): SD, not RMSE (bias ~ 0 for the linear truth; see the bias columns)"}
    pool["r"] = pool.y / pool.line   # SD_emp / (sigma_eff sqrt(L_law))
    meta["r_range_sd_ratio"] = {f"{gr}_{oc}_{sw}": [round(float(q.r.min()), 3), round(float(q.r.max()), 3)]
                                for (gr, oc, sw), q in pool[pool.graph.isin(["ER", "BA", "SBM"])
                                                            & pool.sweep.isin(["deg", "n_fixed_deg"])]
                                .groupby(["graph", "outcome", "sweep"])}
    meta["r_definition"] = "r = SD_emp / (sigma_eff sqrt(L_law)), instance-averaged; verification panels: lin0; SBM lin0 reported here, not drawn"
    json.dump(meta, open(os.path.join(outdir, "fig2_variance_law.json"), "w"), indent=1)
    print("wrote fig2_variance_law.pdf")


if __name__ == "__main__":
    main()
