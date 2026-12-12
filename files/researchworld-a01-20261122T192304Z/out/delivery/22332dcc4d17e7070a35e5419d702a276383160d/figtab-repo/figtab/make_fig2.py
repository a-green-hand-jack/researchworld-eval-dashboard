"""Fig. 2 (claims C1, C2): price against the per-task boost cap B, per rule, per board.

usage: make_fig2.py --results DIR --out DIR [--incumbent own]

Columns = boards (HELM m=57; OLLB m=6; OLLB m=39). Rows: (top) least total boost (depth, points,
log axis), (middle) breadth fraction k*/m, (bottom) share of targets for which B is feasible.
Lines are medians over the targets that are not already first under that rule (rank_rule > 1)
and for which B is feasible; a median is drawn only where at least half of those targets are
feasible. Bands are the interquartile range across targets (spread of the targets, not an
uncertainty of the median). The largest B is the ceiling case (no binding per-task cap).
Rules solved by MILP with a positive optimality gap (Borda, Copeland) are marked in the legend
note via the provenance file; their numbers are upper bounds on the price.
"""
import argparse

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter
import numpy as np

import common
import style

RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
MIN_FEASIBLE = 3
BOARDS = [("helm_mmlu", "HELM MMLU, $m=57$"), ("ollb_bench", "OLLB, $m=6$"), ("ollb_sub", "OLLB, $m=39$")]


def load_price(res, incumbent):
    p, path = common.load(res, "price")
    p = p[(p.incumbent == incumbent) & (p.unit == "points")].copy()
    p["depth"] = p.depth_star.replace(np.inf, np.nan)
    p["kfrac"] = p.k_star / p.m
    p["fe"] = p.feasible.astype(bool)
    return p, path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--incumbent", default="own")
    ap.add_argument("--layout", default="main", choices=["main", "appendix"])
    a = ap.parse_args()
    style.apply()
    p, path = load_price(a.results, a.incumbent)
    main_layout = a.layout == "main"
    rows = ["share", "kfrac"] if main_layout else ["depth", "kfrac", "share"]
    fig, axes = plt.subplots(len(rows), 3, figsize=(5.5, 2.5) if main_layout else style.size("full", 0.78), sharex=True,
                             gridspec_kw=dict(height_ratios=[1] * len(rows) if main_layout else [3, 3, 2]), squeeze=False)
    Bs = sorted(p.B.unique())
    xs = np.arange(len(Bs))
    ntarg = {}
    for j, (b, title) in enumerate(BOARDS):
        d = p[p.board == b]
        ntarg[b] = int(d.target.nunique())
        for r in RULES:
            g = d[d.rule == r]
            st = style.RULE_STYLE[r]
            share, nfe, med, lo, hi, kmed, klo, khi = ([] for _ in range(8))
            for B in Bs:
                gb = g[np.isclose(g.B, B)]
                share.append(gb.fe.mean())
                f = gb[gb.fe]
                nfe.append(len(f))
                ok = len(f) >= MIN_FEASIBLE
                for arr, col, q in ((med, "depth", .5), (lo, "depth", .25), (hi, "depth", .75),
                                    (kmed, "kfrac", .5), (klo, "kfrac", .25), (khi, "kfrac", .75)):
                    arr.append(f[col].quantile(q) if ok else np.nan)
            kw = dict(color=st["color"], marker=st["marker"], ls=st["ls"], label=style.RULE_LABEL[r], ms=3)
            for i, row in enumerate(rows):
                ax = axes[i, j]
                if row == "share":
                    ax.plot(xs, share, **kw)
                    continue
                y, ylo, yhi = (med, lo, hi) if row == "depth" else (kmed, klo, khi)
                ax.plot(xs, y, **{k: v for k, v in kw.items() if k != "marker"})
                # marker area grows with the number of feasible targets behind each median
                ax.scatter(xs, y, s=[1.5 + 26 * n / ntarg[b] for n in nfe], color=st["color"], marker=st["marker"], lw=0, zorder=3)
                if not main_layout:
                    ax.fill_between(xs, ylo, yhi, color=st["color"], alpha=0.08, lw=0)
        axes[0, j].set_title(title, loc="left")
        for i, row in enumerate(rows):
            ax = axes[i, j]
            if row == "depth":
                ax.set_yscale("log"); ax.yaxis.set_minor_formatter(NullFormatter()); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            elif row == "kfrac":
                ax.set_ylim(0, 1.02)
            else:
                ax.set_ylim(-0.03, 1.03)
        axes[-1, j].set_xticks(xs); axes[-1, j].set_xticklabels([f"{B:g}" if B < 100 else "ceil." for B in Bs])
        axes[-1, j].set_xlabel("per-task cap $B$ (points)")
    label = {"depth": "depth (points)", "kfrac": "breadth $k^*/m$", "share": "share feasible"}
    for i, row in enumerate(rows):
        axes[i, 0].set_ylabel(label[row])
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, ncol=7, loc="lower center", bbox_to_anchor=(0.5, -0.045 if not main_layout else -0.06), columnspacing=0.8, handlelength=1.6)
    relayout = lambda: fig.tight_layout(h_pad=0.6, w_pad=0.8)
    relayout()
    name = "fig2_price" if main_layout else "figA_price_depth"
    common.save_fig(fig, a.out, name, [path], relayout=relayout,
                    note=f"incumbent={a.incumbent}; all targets of price.csv per board ({ntarg}; the top-30 under the official rule for OLLB, all 79 models for HELM), "
                         f"as in paper/make_numbers.py; share feasible over all targets; medians of depth and k*/m over the feasible targets, drawn where >= {MIN_FEASIBLE} are feasible, "
                         "marker area grows with the number of feasible targets"
                         + ("" if main_layout else "; band = IQR over targets (spread, not a CI)")
                         + "; Borda/Copeland rows with opt_gap>0 are upper bounds")


if __name__ == "__main__":
    main()
