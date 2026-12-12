"""Fig 2: budget map. Mean P(top-k set differs) against evaluations of f, one panel per (dataset, model).

Input : <results>/cell_metrics.csv (experiment-repo scripts/03_analyze.py), rows with est in {E1, E2}
        (row P: l1_reg=False sweep), stratum == 'pool' (random held-out sample); est == 'E1d' only to
        locate the library default's budget.
Drawn : solid = R1 (two runs of the same estimator differ, U-statistic), dashed = R2 (a run differs from the
        reference); bands = bootstrap CI as delivered; grey lines = 0.05 / 0.10 of the criterion;
        dotted vertical = library default budget (d >= 12) or the enumeration cap 2^d-2 (d <= 11).
Usage : fig2_budget_map.py RESULTS_DIR OUT_DIR [k=3] [datasets comma list]
"""
import sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from common import read_results, DATASET_LABEL, MODEL_KEY

MODELS = ["lr", "gbt", "mlp"]
DEFAULT_ROWS = ["german", "employment", "pubcov", "pima"]


def main(results, out, k=3, datasets=None):
    style.apply()
    cm = read_results(results, "cell_metrics.csv")
    cm = cm[cm.stratum == "pool"]
    datasets = [d for d in (datasets or DEFAULT_ROWS) if d in set(cm.dataset)]
    models = [m for m in MODELS if m in set(cm.model)]
    if not datasets or not models:
        raise SystemExit("no cells in cell_metrics.csv for the requested datasets/models")
    nr, nc = len(datasets), len(models)
    fig, axes = plt.subplots(nr, nc, figsize=(style.TEXT_WIDTH_IN, 1.25 * nr + 0.55), sharey=True, squeeze=False)
    ymax = 0.0
    for i, ds in enumerate(datasets):
        for j, m in enumerate(models):
            ax = axes[i, j]
            g = cm[(cm.dataset == ds) & (cm.model == m)]
            if g.empty:
                ax.set_axis_off()
                ax.text(0.5, 0.5, "not run", transform=ax.transAxes, ha="center", va="center", color="0.3")
                if j == 0:
                    dd = cm[cm.dataset == ds].d
                    ax.text(-0.25, 0.5, f"{DATASET_LABEL.get(ds, ds)}\n($d$={int(dd.iloc[0])})", transform=ax.transAxes,
                            ha="center", va="center", rotation=90)
                continue
            for est in ("E1", "E2"):
                s = g[g.est == est].sort_values("evals")
                if s.empty: continue
                c = style.ESTIMATOR_COLOR[est]
                ax.plot(s.evals, s[f"q{k}"], "-", color=c, marker="o")
                ax.fill_between(s.evals, s[f"q{k}_lo"], s[f"q{k}_hi"], color=c, alpha=0.18, lw=0)
                ax.plot(s.evals, s[f"qref{k}"], "--", color=c, marker="s", mfc="white")
                ymax = max(ymax, s[f"q{k}_hi"].max(), s[f"qref{k}_hi"].max())
            d = int(g.d.iloc[0])
            e1d = g[g.est == "E1d"]
            sweep = g[g.est == "E1"].sort_values("evals")
            if not e1d.empty and (sweep.n_coal == int(e1d.n_coal.iloc[0])).any():
                x = float(sweep[sweep.n_coal == int(e1d.n_coal.iloc[0])].evals.iloc[0]); lab = "default"
            elif d <= 11 and not sweep.empty:
                x = float(sweep.evals.max()); lab = "cap"
            else:
                x = None
            if x is not None:
                ax.axvline(x, color="0.4", ls=":", lw=0.9)
                ax.text(x, 1.0, lab, transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=style.FLOOR_PT, color="0.3")
            for y in style.CRITERION_LINES:
                ax.axhline(y, color="0.6", lw=0.5)
            n = g[g.est.isin(["E1", "E2"])].n_inst
            ax.text(0.45, 0.91, f"$n$={n.min()}" + (f"-{n.max()}" if n.max() != n.min() else ""), transform=ax.transAxes,
                    fontsize=style.FLOOR_PT, color="0.3")
            ax.set_xscale("log")
            ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(base=10, numticks=4))
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            if i == 0: ax.set_title(style.MODEL_LABEL[MODEL_KEY[m]], pad=10)
            if j == 0: ax.set_ylabel(f"{DATASET_LABEL.get(ds, ds)}\n($d$={d})")
            if i == nr - 1: ax.set_xlabel("evaluations of $f$")
    for ax in axes.ravel():
        ax.set_ylim(0, min(1.0, max(0.12, ymax * 1.05)))
    kk = f"$k$={k}"
    h = [plt.Line2D([], [], color=style.ESTIMATOR_COLOR[e], marker="o") for e in ("E1", "E2")] + \
        [plt.Line2D([], [], color="0.3", ls="-"), plt.Line2D([], [], color="0.3", ls="--", marker="s", mfc="white")]
    fig.legend(h, [style.ESTIMATOR_LABEL["E1"], style.ESTIMATOR_LABEL["E2"], f"R1: two runs differ, top-{k}", f"R2: run differs from reference"],
               loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    os.makedirs(out, exist_ok=True)
    fn = os.path.join(out, f"fig2_budget_map_k{k}.pdf")
    style.save(fig, fn); print("wrote", fn)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 3, a[4].split(",") if len(a) > 4 else None)
