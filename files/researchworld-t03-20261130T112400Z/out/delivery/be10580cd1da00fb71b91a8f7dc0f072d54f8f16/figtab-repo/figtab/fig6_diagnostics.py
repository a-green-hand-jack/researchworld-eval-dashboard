"""Fig 6 (claim C5): can a single run tell whether a rerun would agree?

Reads diagnostics_summary (E4): AUROC of each within-run diagnostic for flagging the runs whose conclusion
a rerun would not reproduce (level pooled_budgets; each point is one dataset x model cell, 9 cells; German on
its test half, the other datasets held out from the logistic fit; interval of each point is in Table 3's source
and not drawn). Panels (a) top-1 and (b) top-3 set. Reads adaptive_curve for (c): each adaptive-budget policy
(a larger run only for the runs flagged by z_boot) against ONE fixed run at the same mean cost: analysis's `gain`
(adaptive minus the interpolated fixed run) with its cluster-bootstrap 95% interval over the 30 test instances; the
203 settings inside the measured range are ordered by gain and coloured by whether the interval is above 0, includes 0
or is below 0.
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

DIAGS = [("budget_only", "budget only"), ("margin", "margin"), ("gap", "gap"), ("z_cl", "z (closed form)"),
         ("z_boot", "z (bootstrap)"), ("logistic", "logistic combination")]


def cell_rows(ds, conclusion):
    ok = ((ds.dataset == "German") & (ds.split == "test")) | ((ds.dataset != "German") & (ds.split == "held-out dataset test"))
    return ds[(ds.level == "pooled_budgets") & (ds.metric == "auroc") & (ds.conclusion == conclusion) & ok]


def main(results_dir, out):
    style.apply()
    ds, s1 = io.load(results_dir, "diagnostics_summary")
    ac, s2 = io.load(results_dir, "adaptive_curve")
    models = [m for m in style.MODEL_ORDER if m in set(ds.model)]
    fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_W, 2.7), gridspec_kw=dict(width_ratios=[1.1, 0.75, 1.1]),
                             layout="constrained")
    for ax, (conc, ttl) in zip(axes[:2], [("top1", "(a) top-1 equal"), ("top3", "(b) top-3 set")]):
        au = cell_rows(ds, conc)
        for y, (dg, _) in enumerate(DIAGS):
            r = au[au.diagnostic == dg]
            for off, m in zip(np.linspace(-0.27, 0.27, len(models)), models):
                for _, q in r[r.model == m].iterrows():
                    ax.plot(q.value, y + off + (0.0 if q.dataset == "German" else 0.0), marker=style.MODEL_MARK[m],
                            color=style.MODEL_COLOR[m], ms=2.8, ls="none", mew=0.4, alpha=0.9)
            if len(r):
                ax.plot([r.value.median()] * 2, [y - 0.42, y + 0.42], color=style.INK, lw=1.0, zorder=0)
        ax.axvline(0.5, color=style.MUTED, lw=0.7, ls=(0, (3, 2)))
        ax.set_xlim(0.2, 1.0)
        ax.set_xlabel("AUROC")
        ax.set_title(ttl, loc="left", fontsize=8)
        ax.grid(axis="x", lw=0.3, color="#dddddd")
        ax.set_yticks(range(len(DIAGS)))
        ax.set_yticklabels([lab for _, lab in DIAGS] if ax is axes[0] else [])
        ax.set_ylim(len(DIAGS) - 0.4, -0.6)
    ad = ac[(ac.policy == "adaptive") & ac.gain.notna()].sort_values("gain", ascending=False).reset_index(drop=True)
    c = axes[2]
    c.hlines(ad.index, ad.gain_lo, ad.gain_hi, color="#c8c8c8", lw=0.45, zorder=1)
    state = np.where(ad.gain_lo > 0, "above", np.where(ad.gain_hi < 0, "below", "includes"))
    for st_, col, mk in (("above", style.OI["blue"], "o"), ("includes", style.MUTED, "o"), ("below", style.OI["verm"], "o")):
        sel = state == st_
        c.plot(ad.gain[sel], ad.index[sel], ls="none", marker=mk, color=col, ms=1.9, mew=0.0, zorder=3)
    c.axvline(0, color=style.INK, lw=0.7, ls=(0, (3, 2)), zorder=2)
    above, below = int((state == "above").sum()), int((state == "below").sum()); mid = len(ad) - above - below
    c.text(0.03, 0.97, f"{len(ad)} settings, 95% interval:\n{above} above 0 (blue)\n{mid} include 0 (grey)\n{below} below 0 (red)",
           transform=c.transAxes, va="top", ha="left", fontsize=7.5, color=style.INK,
           bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0), zorder=5)
    c.set_ylim(len(ad), -1)
    c.set_xlim(ad.gain_lo.min() - 0.003, ad.gain_hi.max() + 0.003)
    c.set_yticks([])
    c.set_xlabel("gain, adaptive minus fixed")
    c.grid(axis="x", lw=0.3, color="#dddddd")
    c.set_title("(c) top-1 gain", loc="left", fontsize=8)
    fig.legend(handles=[Line2D([], [], color=style.MODEL_COLOR[m], marker=style.MODEL_MARK[m], ms=3, ls="none", label=m)
                        for m in models] + [Line2D([], [], color=style.INK, lw=1.0, label="median over cells")],
               loc="outside lower center", ncol=len(models) + 1, frameon=False, fontsize=7.5)
    fig.savefig(out)
    print(f"Fig6 <- {s1}, {s2}; points = dataset x model cells (pooled budgets); (c) analysis's gain with its cluster-bootstrap interval, "
          f"{len(ad)} adaptive settings inside the measured range")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
