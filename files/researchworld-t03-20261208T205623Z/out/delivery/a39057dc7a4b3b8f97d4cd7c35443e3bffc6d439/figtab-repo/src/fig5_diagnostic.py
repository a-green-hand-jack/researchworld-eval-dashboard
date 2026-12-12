"""Fig 5 (diagnostic): (a) reliability diagram of the predicted top-3 flip probability from one run's gap/SE and its
comparators, (b) Brier score and AUC with 95% CIs, (c) sequential stopping vs a fixed budget (q3 against mean
evaluations of f), (d) spend distribution of the stopping rule.

Reads diagnostic_rows.csv, diagnostic_summary.csv, stopping.csv, cell_metrics.csv from RESULTS_DIR.
usage: fig5_diagnostic.py RESULTS_DIR OUT_DIR
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from common import read_results

SCORERS = [("prior", "no information"), ("gap_only", "gap only"), ("se_only", "SE only"),
           ("gap_se", "gap/SE (one run)"), ("oracle_gap_se", "gap/SE (reference gap)")]
SC_STYLE = {"prior": dict(color="0.55", marker="x", ls=":"), "gap_only": dict(color="0.35", marker="^", ls="--"),
            "se_only": dict(color="0.35", marker="s", ls="-."), "gap_se": dict(color="#000000", marker="o", ls="-"),
            "oracle_gap_se": dict(color="0.6", marker="D", ls="-")}


def reliability(rows, scorer, nb=8):
    x = rows["p_" + scorer].to_numpy()
    y = rows.q_loo.to_numpy()
    if scorer == "prior":
        return np.array([x.mean()]), np.array([y.mean()])
    edges = np.unique(np.quantile(x, np.linspace(0, 1, nb + 1)))
    b = np.clip(np.digitize(x, edges[1:-1]), 0, len(edges) - 2)
    px = np.array([x[b == i].mean() for i in range(len(edges) - 1) if (b == i).any()])
    py = np.array([y[b == i].mean() for i in range(len(edges) - 1) if (b == i).any()])
    return px, py


def main(results_dir, out_dir):
    style.apply()
    rows = read_results(results_dir, "diagnostic_rows.csv")
    rows = rows[~rows.enum & rows.p_gap_se.notna()]
    summ = read_results(results_dir, "diagnostic_summary.csv")
    stop = read_results(results_dir, "stopping.csv")
    cells = read_results(results_dir, "cell_metrics.csv")
    cells = cells[cells.stratum == "pool"]

    fig = plt.figure(figsize=(style.TEXT_WIDTH_IN - 0.15, 4.9))
    gs = fig.add_gridspec(2, 4, left=0.1, right=0.99, top=0.95, bottom=0.2, hspace=0.6, wspace=0.85)
    # (a) reliability diagram
    ax = fig.add_subplot(gs[0, 0:2])
    ax.plot([0, 1], [0, 1], color="0.75", lw=0.8)
    for sc, lab in SCORERS:
        px, py = reliability(rows, sc)
        ax.plot(px, py, label=lab, ms=3.5, lw=1.0, **SC_STYLE[sc])
    ax.set_xlabel("predicted flip probability")
    ax.set_ylabel("observed flip prob. $q_3$")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_title("(a) held-out calibration", loc="left", fontsize=style.MIN_PT)
    handles_a = ax.get_lines()[1:]
    # (b) Brier and AUC with 95% CIs, same marker per scorer as in (a), same order top to bottom
    ys = np.arange(len(SCORERS))[::-1]
    for j, (metric, lab) in enumerate((("brier", "Brier score (lower better)"), ("auc", "AUC (higher better)"))):
        a = fig.add_subplot(gs[0, 2 + j])
        for yy, (sc, _) in zip(ys, SCORERS):
            r = summ[(summ.scorer == sc) & (summ.metric == metric)].iloc[0]
            a.errorbar(r.value, yy, xerr=[[r.value - r.lo], [r.hi - r.value]], fmt=SC_STYLE[sc]["marker"],
                       color=SC_STYLE[sc]["color"], ms=3.5, lw=1.0, capsize=1.5)
        a.set_yticks([])
        a.set_xlabel(lab.split(" (")[0])
        a.set_ylim(-0.6, len(SCORERS) - 0.4)
        a.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(2))
        a.spines["left"].set_visible(False)
        a.set_title("(b) score" if j == 0 else "", loc="left", fontsize=style.MIN_PT)
    # (c) stopping vs fixed budget, pooled with equal weight over the cells that have a stopping row
    ax = fig.add_subplot(gs[1, 0:2])
    keys = stop[["dataset", "model"]].drop_duplicates()
    for est in ("E1", "E2"):
        col = style.ESTIMATOR_COLOR[est]
        s = stop[stop.est == est]
        cs = cells[(cells.est == est)].merge(keys, on=["dataset", "model"])
        fixed = cs.groupby("bi")[["evals", "q3"]].mean()
        ax.plot(fixed.evals, fixed.q3, color=col, lw=1.0, ls="--", marker="s", mfc="white", ms=3.5)
        g = s.groupby("z_star")[["mean_evals", "q3_stop", "q3_stop_lo", "q3_stop_hi"]].mean()
        ax.errorbar(g.mean_evals, g.q3_stop, yerr=[g.q3_stop - g.q3_stop_lo, g.q3_stop_hi - g.q3_stop], color=col,
                    marker="o", ms=3.5, lw=1.0, capsize=1.5)
        for zs, r in g.iterrows():
            ax.annotate(f"{int(zs)}", (r.mean_evals, r.q3_stop), textcoords="offset points", xytext=(3, 3),
                        fontsize=style.MIN_PT, color=col)
    for t in style.CRITERION_LINES:
        ax.axhline(t, color="0.7", lw=0.6)
    ax.set_xscale("log")
    ax.set_xlabel("mean evaluations of $f$")
    ax.set_ylabel("$q_3$ of the procedure")
    ax.set_title("(c) stopping vs fixed budget", loc="left", fontsize=style.MIN_PT)
    # (d) spend distribution
    ax = fig.add_subplot(gs[1, 2:4])
    for est in ("E1", "E2"):
        col = style.ESTIMATOR_COLOR[est]
        g = stop[stop.est == est].groupby("z_star")[["evals_p10", "evals_p50", "evals_p90"]].mean()
        ax.fill_between(g.index, g.evals_p10, g.evals_p90, color=col, alpha=0.2, lw=0)
        ax.plot(g.index, g.evals_p50, color=col, marker="o", ms=3.5, lw=1.0)
    ax.set_yscale("log")
    ax.set_xlabel("stopping threshold $z$* on gap/SE")
    ax.set_ylabel("evaluations spent")
    ax.set_title("(d) spend: median, 10--90%", loc="left", fontsize=style.MIN_PT)
    h = list(handles_a) + [plt.Line2D([], [], color=style.ESTIMATOR_COLOR[e], lw=1.2) for e in ("E1", "E2")]
    h += [plt.Line2D([], [], color="0.3", ls="--", marker="s", mfc="white", ms=3.5),
          plt.Line2D([], [], color="0.3", marker="o", ms=3.5)]
    lab = [l for _, l in SCORERS] + [style.ESTIMATOR_LABEL["E1"], style.ESTIMATOR_LABEL["E2"], "fixed budget",
                                      "stopping rule (label: $z$*)"]
    fig.legend(h, lab, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.0))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "fig5_diagnostic.pdf")
    style.save(fig, path)
    print("wrote", path)


if __name__ == "__main__":
    main(*sys.argv[1:3])
