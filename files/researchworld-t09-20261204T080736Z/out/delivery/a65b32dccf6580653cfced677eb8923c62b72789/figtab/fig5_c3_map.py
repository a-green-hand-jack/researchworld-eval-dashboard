"""Fig. 5 (C3): where the pooled regression beats or loses to named comparators, paired on identical draws.

Input: experiment-repo results/summary/c3_paired_e3_map.csv (one row per graph x design x p x form x A x B: paired
difference of log RMSE of A against B from the same assignments and noise, influence-function SE, verdict at
2 SE, ht_share_full_T). A = reg_frac (pooled regression, fraction feature). Where the file holds two rows for one
pair (a second row on the replication subset shared with Han-Ugander), the row with more pairs is drawn.
Comparators and their design: Chin-type separate-slope linear (chin_frac) under Bernoulli and cluster designs, Han-Ugander (hu), difference in means (dim)
and oracle form (oracle_form) under Bernoulli(p); Hajek (hajek_1) under the cluster design (its own design: it needs
full exposure, which Bernoulli almost never gives). Colour = log of RMSE(A)/RMSE(B), clipped at +-ln 4; grey = verdict
'tie' (paired difference within 2 SE); '=' = the two estimators are identical in that cell.
Usage: python fig5_c3_map.py C3_PAIRED_E3_MAP_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.patches import Patch

sys.path.insert(0, os.path.dirname(__file__))
import pool
import style

NEED = ["graph", "design", "p", "outcome", "A", "B", "n_pairs", "n_nan_pairs", "dlog_rmse", "dlog_se", "ratio_rmse",
        "z", "verdict", "ht_share_full_T", "identical"]
ROWS = [("chin_frac", "bern", "Chin-type\nlinear, Bern."), ("chin_frac", "cluster", "Chin-type\nlinear, cluster"),
        ("hu", "bern", "Han–\nUgander, Bern."),
        ("hajek_1", "cluster", "Hájek\n(cluster)"), ("dim", "bern", "diff. in means,\nBern. (floor)"),
        ("oracle_form", "bern", "oracle form,\nBern. (ref.)")]
FORMS = [("linear", "linear"), ("countlin", "linear in count"), ("quad1", "quadratic $+$"),
         ("quad-1", "quadratic $-$"), ("sat4", "saturating"), ("convex4", "convex"), ("thresh0.5", "step"),
         ("hetdeg", "degree-het."), ("twohop", "2-hop")]
GRAPHS = ["ER", "BA", "SBM"]
PS = [0.1, 0.3, 0.5]
CLIP = np.log(4)
BAND = 0.05   # equivalence band: |dlog RMSE| < 0.05 is a tie in the paper's sentences (Outline rev. 8)


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    d = pd.read_csv(src)
    pool.need(d, NEED, src)
    d = d[d.A == "reg_frac"].sort_values("n_pairs").drop_duplicates(["graph", "design", "p", "outcome", "B"],
                                                                    keep="last")
    sel = pd.concat([d[(d.B == b) & (d.design == ds)].assign(row=i) for i, (b, ds, _) in enumerate(ROWS)])
    pool.complete(sel[["graph", "design", "p", "outcome", "B", "verdict", "identical", "n_pairs", "row"]],
                  ["graph", "design", "p", "outcome", "B", "verdict", "identical", "n_pairs", "row"], src)
    ps_cluster = sorted(d[d.design == "cluster"].p.unique().tolist())   # the cluster design was run at these p only
    want = sum(len(GRAPHS) * len(FORMS) * len(PS if ds == "bern" else ps_cluster) for _, ds, _ in ROWS)
    sel = sel[sel.outcome.isin([f for f, _ in FORMS]) & sel.graph.isin(GRAPHS) & sel.p.isin(PS)]
    if len(sel) != want:
        raise SystemExit(f"{src}: {len(sel)} of {want} cells of the grid present")
    sel = sel.assign(val=sel.dlog_rmse.clip(-CLIP, CLIP))
    cmap = LinearSegmentedColormap.from_list("lw", ["#0072B2", "#FFFFFF", "#D55E00"])
    style.apply()
    fig, axes = plt.subplots(len(ROWS), len(GRAPHS), figsize=(style.width(), 5.0), sharex=True, sharey=True)
    for i, (b, ds, lab) in enumerate(ROWS):
        for j, gr in enumerate(GRAPHS):
            ax = axes[i, j]
            q = sel[(sel.row == i) & (sel.graph == gr)]
            M = np.full((len(PS), len(FORMS)), np.nan)
            T = np.zeros_like(M, dtype=bool)
            E = np.zeros_like(M, dtype=bool)
            W = np.zeros_like(M, dtype=bool)   # marked at 2 SE but inside the equivalence band
            for a, p in enumerate(PS):
                for c, (f, _) in enumerate(FORMS):
                    r = q[(q.p == p) & (q.outcome == f)]
                    if r.empty:
                        continue   # cell not in the grid (cluster design: p = 0.1 not run)
                    r = r.iloc[0]
                    M[a, c] = r.val
                    T[a, c] = r.verdict == "tie"
                    E[a, c] = r.verdict == "identical"
                    W[a, c] = r.verdict in ("A_wins", "A_loses") and abs(r.dlog_rmse) < BAND
            ax.imshow(np.where(T | E, np.nan, M), cmap=cmap, vmin=-CLIP, vmax=CLIP, aspect="auto",
                      interpolation="nearest")
            for a, c in zip(*np.where(T)):
                ax.add_patch(plt.Rectangle((c - .5, a - .5), 1, 1, color="0.85", lw=0))
            for a, c in zip(*np.where(W)):
                ax.text(c, a, "·", ha="center", va="center", fontsize=style.BASE_PT + 4, fontweight="bold")
            for a, c in zip(*np.where(E)):
                ax.text(c, a, "=", ha="center", va="center", fontsize=style.BASE_PT)
            ax.set_xticks(range(len(FORMS)))
            ax.set_yticks(range(len(PS)))
            ax.set_yticklabels([f"{p:g}" for p in PS])
            ax.set_xticks(np.arange(-.5, len(FORMS), 1), minor=True)
            ax.set_yticks(np.arange(-.5, len(PS), 1), minor=True)
            ax.grid(which="minor", color="white", lw=0.8)
            ax.tick_params(which="both", length=0)
            for s in ax.spines.values():
                s.set_visible(False)
            if i == 0:
                ax.set_title(gr)
            if j == 0:
                ax.set_ylabel(lab, rotation=0, ha="right", va="center", labelpad=4)
            if i == len(ROWS) - 1:
                ax.set_xticklabels([l for _, l in FORMS], rotation=90)
    fig.subplots_adjust(left=0.19, right=0.77, top=0.95, bottom=0.17, hspace=0.12, wspace=0.08)
    cax = fig.add_axes([0.80, 0.42, 0.022, 0.42])
    sm = plt.cm.ScalarMappable(norm=plt.Normalize(-CLIP, CLIP), cmap=cmap)
    cb = fig.colorbar(sm, cax=cax)
    cb.set_ticks(np.log([0.25, 0.5, 1, 2, 4]))
    cb.set_ticklabels(["0.25", "0.5", "1", "2", "4"])
    cb.outline.set_visible(False)
    cax.set_title("RMSE ratio\nreg. / other", fontsize=style.BASE_PT, loc="left")
    fig.legend(handles=[Patch(color="0.85", label="tie"), Patch(fc="white", ec="none", label="= identical"),
                        Line2D([], [], ls="", marker="$\\cdot$", color="k", ms=6, label="within 5%")],
               loc="lower left", bbox_to_anchor=(0.79, 0.2), frameon=False, handletextpad=0.3)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, "fig5_c3_map.pdf"))
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12",
                                   "HEAD"], text=True).strip()
    summ = {}
    for i, (b, ds, _) in enumerate(ROWS):
        q = sel[sel.row == i]
        summ[f"{b}/{ds}"] = {k: int((q.verdict == v).sum()) for k, v in
                             [("regression_wins", "A_wins"), ("regression_loses", "A_loses"), ("tie", "tie"),
                              ("identical", "identical")]}
        inb = q.dlog_rmse.abs() < BAND
        for k, v in [("regression_wins", "A_wins"), ("regression_loses", "A_loses")]:
            summ[f"{b}/{ds}"][k + "_outside_5pct_band"] = int(((q.verdict == v) & ~inb).sum())
        summ[f"{b}/{ds}"]["n_pairs_min"] = int(q.n_pairs.min())
    by = {}
    for i, (b, ds, _) in enumerate(ROWS):
        if b != "chin_frac":
            continue
        q = sel[sel.row == i]
        by[f"{b}/{ds}/by_p"] = {f"{p:g}": {v: int((q[q.p == p].verdict == v).sum()) for v in ("A_wins", "A_loses", "tie")}
                                for p in sorted(q.p.unique())}
        by[f"{b}/{ds}/by_form"] = {f: {v: int((q[q.outcome == f].verdict == v).sum()) for v in ("A_wins", "A_loses", "tie")}
                                   for f, _ in FORMS}
    hj = sel[sel.B == "hajek_1"]
    hv = hj.ht_share_full_T.dropna()
    meta = {"input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/fig5_c3_map.py", "A": "reg_frac (pooled regression, fraction feature)",
            "cells_drawn": int(len(sel)), "cluster_design_p": ps_cluster, "graphs": GRAPHS, "p": PS,
            "rule": "win/loss where |paired dlog RMSE| > 2 influence-function SE, else tie",
            "equivalence_band": "|dlog RMSE| < 0.05 (dot in the cell); counts outside the band are in counts",
            "colour_clip": "RMSE ratio clipped at 4 and 1/4",
            "counts": summ, "counts_chin_by_p_and_form": by,
            "hajek_cluster_share_units_full_exposure_range": [round(float(hv.min()), 4), round(float(hv.max()), 4)],
            "hajek_cluster_share_missing_cells": int(hj.ht_share_full_T.isna().sum()),
            "hu_note": "Han-Ugander: first 150 replications per instance (e3b_hu)"}
    json.dump(meta, open(os.path.join(outdir, "fig5_c3_map.json"), "w"), indent=1)
    print("wrote fig5_c3_map.pdf")


if __name__ == "__main__":
    main()
