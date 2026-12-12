"""Fig. 4 (claims C2, C3): no rule is cheapest throughout; the order of two rules depends on board, incumbent and budget.

usage: make_fig4.py --results DIR --out DIR [--incumbent own]

Forest plot of the paired price ratio price(A) / price(B) (exp of `mean_log_ratio`; total boost in points; ratio < 1:
A is cheaper) for every pair of the six rules of Fig. 1, one panel per board. Filled circle: per-task cap B = 10 points;
open square: ceilings only (no cap). Whiskers: 95% cluster bootstrap by target family (`ci_lo_family`, `ci_hi_family`). Pairs
with fewer than 5 family clusters have no informative CI and are drawn in grey without whiskers. Targets already
first (price 0) and targets infeasible at the cap are excluded from each pair (counts in the provenance note); the
share of targets with A cheaper is written out to fig4_forest.shares.csv (name = --name). An estimate outside the axis range
is drawn as a triangle on the axis edge.
"""
import argparse
import os

import matplotlib.ticker
import numpy as np
import pandas as pd

import common
import style

RULES = ["mean", "median", "min", "borda", "plurality", "copeland"]
BOARDS = ["helm_mmlu", "ollb_bench", "ollb_sub"]
SHORT = {"mean": "mean", "median": "median", "min": "min", "borda": "Borda", "plurality": "plurality", "copeland": "Copeland"}
LO, HI = 1 / 300, 300


def get(pr, board, a, b, B, inc):
    q = pr[(pr.board == board) & (pr.metric == "depth") & (pr.incumbent == inc) & np.isclose(pr.B, B)]
    x = q[(q.rule_a == a) & (q.rule_b == b)]
    if len(x):
        r = x.iloc[0]
        return r.mean_log_ratio, r.ci_lo_family, r.ci_hi_family, r.share_a_cheaper, r.n_targets, r.n_family_clusters, bool(r.ci_informative)
    x = q[(q.rule_a == b) & (q.rule_b == a)]
    if len(x):
        r = x.iloc[0]
        return -r.mean_log_ratio, -r.ci_hi_family, -r.ci_lo_family, 1 - r.share_a_cheaper, r.n_targets, r.n_family_clusters, bool(r.ci_informative)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--incumbent", default="own"); ap.add_argument("--name", default="fig4_forest")
    a = ap.parse_args()
    style.apply()
    pr, p = common.load(a.results, "paired")
    pairs = [(x, y) for i, x in enumerate(RULES) for y in RULES[i + 1:]]
    fig, axs = style.figure(3.1, 1, 3, sharey=True)
    yy = np.arange(len(pairs))[::-1]
    mn = style.venue()["min_font_pt"]
    rows = []
    for ax, board in zip(axs, BOARDS):
        for (x, y), ypos in zip(pairs, yy):
            for B, mk, off in ((10.0, "o", 0.16), (100.0, "s", -0.16)):
                g = get(pr, board, x, y, B, a.incumbent)
                if g is None or np.isnan(g[0]):
                    continue
                est, lo, hi, share, n, ncl, inf = g
                rows.append(dict(board=board, A=x, B=y, cap=B, ratio=np.exp(est), share_A_cheaper=share, n_targets=n, n_family_clusters=ncl, ci_informative=inf))
                col = "#000000" if inf else "#9a9a9a"
                yp = ypos + off
                if inf and not np.isnan(lo):
                    ax.plot([np.exp(max(lo, np.log(LO))), np.exp(min(hi, np.log(HI)))], [yp, yp], color=col, lw=1.0, solid_capstyle="butt")
                r = np.exp(est)
                if r < LO or r > HI:
                    ax.plot(LO if r < LO else HI, yp, marker="<" if r < LO else ">", color=col, ms=4.2, ls="none")
                else:
                    ax.plot(r, yp, marker=mk, color=col, mfc=col if B == 10.0 else "white", ms=3.6, ls="none", mew=0.9)
        ax.axvline(1, color="k", lw=0.8)
        ax.set_xscale("log"); ax.set_xlim(LO, HI)
        ax.set_xticks([0.01, 0.1, 1, 10, 100])
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(style.BOARD_LABEL[board], loc="left", fontsize=mn + 0.5)
        ax.set_xlabel("price of A / price of B")
        ax.grid(axis="y", visible=False)
        for k in range(1, len(RULES) - 1):   # separators between the groups of pairs that share A
            pass
        ax.set_ylim(-0.7, len(pairs) - 0.3)
    ax_l = axs[0]
    ax_l.set_yticks(yy); ax_l.set_yticklabels([f"{SHORT[x]} vs {SHORT[y]}" for x, y in pairs])
    # separators between pair groups with the same A
    cum = 0
    for i, x in enumerate(RULES[:-2]):
        cum += len(RULES) - 1 - i
        for ax in axs:
            ax.axhline(len(pairs) - cum - 0.5, color="#bbbbbb", lw=0.4)
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], marker="o", color="k", ls="none", label="cap $B=10$ points"),
          Line2D([], [], marker="s", color="k", mfc="white", ls="none", label="no cap"),
          Line2D([], [], marker="o", color="#9a9a9a", ls="none", label="fewer than 5 family clusters (no CI)")]
    fig.legend(handles=hs, loc="outside lower center", ncol=3, columnspacing=1.5)
    common.save_fig(fig, a.out, a.name, [p],
                    note=f"incumbent={a.incumbent}; metric=depth (total boost, points); ratio = exp(mean_log_ratio) of rule A vs rule B, "
                         "pairs flipped when only the reverse is stored; family-cluster CIs; zero-price and infeasible targets excluded per pair")
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(a.out, a.name + ".shares.csv"), index=False, float_format="%.4g")


if __name__ == "__main__":
    main()
