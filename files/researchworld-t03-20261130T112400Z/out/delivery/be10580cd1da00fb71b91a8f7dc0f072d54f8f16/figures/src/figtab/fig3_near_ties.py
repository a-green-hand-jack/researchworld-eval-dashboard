"""Fig 3 (claim C2): per-instance reproducibility against the normalised exact gap.

Reads instance_agreement. Rows = conclusion type (top-1, top-3 set), columns = dataset.
Per model: instances sorted into equal-count bins of log10(gap/S) (presentation only);
line = mean agreement in the bin, band = 95% percentile bootstrap over the instances in the bin
(200 resamples, seed 0). Vertical dashed line = the tie cut tau = 0.05.
Budget: arm B at n_coalitions = BUDGET_MULT * d  (common below-default budget); or --default:
the shipped default budget of A_K for d >= 12 datasets.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

TAU = 0.05
NBINS = 8
BUDGET_MULT = 8
ROWS = [("top1_agree", "top-1 equal"), ("jaccard_k", "top-3 Jaccard")]


def binned(x, y, rng):
    lx = np.log10(np.clip(x, 1e-5, None))
    edges = np.quantile(lx, np.linspace(0, 1, NBINS + 1))
    idx = np.clip(np.searchsorted(edges, lx, side="right") - 1, 0, NBINS - 1)
    xs, ms, lo, hi = [], [], [], []
    for b in range(NBINS):
        yb = y[idx == b]
        if len(yb) < 3:
            continue
        boots = rng.choice(yb, size=(200, len(yb))).mean(axis=1)
        xs.append(10 ** np.median(lx[idx == b]))
        ms.append(yb.mean()); lo.append(np.quantile(boots, .025)); hi.append(np.quantile(boots, .975))
    return map(np.array, (xs, ms, lo, hi))


def main(results_dir, out, default=False):
    style.apply()
    ia, src = io.load(results_dir, "instance_agreement")
    if default:
        ia = ia[(ia.arm == "A_K") & ia.is_default_budget & (ia.d >= 12)]
        what = "A_K at its default budget (d >= 12)"
    else:
        ia = ia[(ia.arm == "B") & (ia.n_coalitions == BUDGET_MULT * ia.d)]
        what = f"arm B, {BUDGET_MULT}d coalitions"
    if ia.empty:
        print(f"Fig3: no rows for {what}; nothing drawn")
        sys.exit(3)
    datasets = list(ia.drop_duplicates("dataset").sort_values("d").dataset)
    fig, axes = plt.subplots(2, len(datasets), figsize=(style.TEXT_W, 3.4), sharey=True,
                             sharex=True, squeeze=False)
    rng = np.random.default_rng(0)
    for j, ds in enumerate(datasets):
        for i, (meas, lab) in enumerate(ROWS):
            ax = axes[i][j]
            kk = 1 if meas == "top1_agree" else 3
            sub = ia[(ia.dataset == ds) & (ia.k == kk)]
            for m in [m for m in style.MODEL_ORDER if m in set(sub.model)]:
                s = sub[sub.model == m]
                x, mu, lo, hi = binned(s.gap_over_S.to_numpy(), s[meas].to_numpy(), rng)
                c = style.MODEL_COLOR[m]
                ax.fill_between(x, lo, hi, color=c, alpha=0.15, lw=0)
                ax.plot(x, mu, color=c, marker=style.MODEL_MARK[m], ms=2.5, label=m)
            ax.axvline(TAU, color=style.MUTED, lw=0.7, ls=(0, (3, 2)))
            ax.set_xscale("log"); style.plain_log_axis(ax.xaxis)
            ax.set_xticks([0.01, 0.1]); ax.set_xticklabels(["0.01", "0.1"])  # 0.001 collides with 0.01 at this width
            ax.set_ylim(-0.02, 1.04)
            ax.set_yticks([0, 0.5, 1.0]); ax.set_yticklabels(["0", ".5", "1"])
            if i == 0:
                ax.set_title(f"{style.SHORT.get(ds, ds)}\nd={int(sub.d.iloc[0])}" if len(sub) else ds)
            if j == 0:
                ax.set_ylabel(lab)
    fig.supxlabel("exact gap Δ_k / S between the k-th and (k+1)-th |attribution|", y=0.14)
    fig.legend(handles=[Line2D([], [], color=style.MODEL_COLOR[m], marker=style.MODEL_MARK[m], ms=3, label=m)
                        for m in style.MODEL_ORDER if m in set(ia.model)]
               + [Line2D([], [], color=style.MUTED, ls=(0, (3, 2)), lw=0.7, label="tie cut τ = 0.05")],
               loc="lower center", ncol=6, bbox_to_anchor=(0.5, 0.0))
    fig.subplots_adjust(left=0.12, right=0.99, top=0.86, bottom=0.27, hspace=0.12, wspace=0.1)
    fig.savefig(out)
    print(f"Fig3 <- {src}; {what}; bins={NBINS} equal-count; band=instance bootstrap in bin (presentation)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("results_dir"); ap.add_argument("out")
    ap.add_argument("--default", action="store_true")
    a = ap.parse_args()
    main(a.results_dir, a.out, a.default)
