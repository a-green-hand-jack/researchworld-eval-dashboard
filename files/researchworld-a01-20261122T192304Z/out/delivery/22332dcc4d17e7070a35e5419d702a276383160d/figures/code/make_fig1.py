"""Fig. 1 (claim C1): real targets on one real board, breadth-depth frontier per rule.

usage: make_fig1.py --results DIR --out DIR [--board helm_mmlu] [--B 10] [--incumbent own]
                    [--target-a MODEL] [--target-b MODEL]

Two panels, each one real target. Targets are chosen by stated rules (also written to the
provenance note), because the figure is an example, not an average (Fig. 2 is the average):
  (a) the representative target: among targets not already first under any drawn rule
      (k* > 0) and with a finite frontier for all drawn rules, the one whose minimum feasible
      breadth per rule is closest to the board median per rule (sum of |k* - median k*|);
  (b) the counter-example: among the same targets, the one with the largest k*(median) - k*(mean)
      when mean is not dearer than median; absent if no target has mean cheaper in breadth.
Lines start (open marker) at the least feasible breadth k*; below it the cap B makes the target unreachable.
y is symlog (linear below 1 point) so that near-zero boosts stay visible.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np

import common
import style

DRAWN = ["mean", "median", "min", "borda", "plurality"]


def kstar_table(fr, rules):
    f = fr[fr.feasible.astype(bool) & fr.rule.isin(rules)]
    ks = f.groupby(["model", "rule"]).k.min().unstack()
    return ks.reindex(columns=rules)


def pick(fr, rules):
    ks = kstar_table(fr, rules).dropna()
    ks = ks[(ks > 0).all(axis=1)]
    med = ks.median()
    a = (ks - med).abs().sum(axis=1).idxmin()
    cand = ks[ks["mean"] <= ks["median"]].drop(index=a, errors="ignore")
    b = (cand["median"] - cand["mean"]).idxmax() if len(cand) else None
    return a, b, ks


def panel(ax, g, rules, label, B, m):
    for r in rules:
        d = g[(g.rule == r) & g.feasible.astype(bool)].sort_values("k")
        d = d[d.k > 0]
        if d.empty:
            continue
        ax.plot(d.k, d.depth, label=style.RULE_LABEL[r], markevery=max(1, m // 10), **style.RULE_STYLE[r])
        ax.plot(d.k.iloc[0], d.depth.iloc[0], marker="o", mfc="white", mec=style.RULE_STYLE[r]["color"], ms=5.5, ls="none", zorder=5)
    for r in rules:                       # a rule whose boost is the tie-break epsilon plots at 0 on the symlog axis: say so
        d = g[(g.rule == r) & g.feasible.astype(bool)]
        if len(d) and d.depth.max() <= 1e-5:
            ax.annotate(f"{style.RULE_LABEL[r]}: $\\epsilon=10^{{-6}}$ pt, a tie-break",
                        (m * 0.55, 0), (m * 0.5, 0.35), color=style.RULE_STYLE[r]["color"], fontsize=style.venue()["min_font_pt"],
                        ha="center", va="center", arrowprops=dict(arrowstyle="-", color=style.RULE_STYLE[r]["color"], lw=0.5))
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_ylim(bottom=0)
    ax.set_yticks([0, 1, 10, 100]); ax.set_yticklabels(["0", "1", "10", "100"])
    ax.set_xlim(0, m)
    ax.set_xlabel("tasks touched $k$ (breadth)")
    ax.set_title(label, loc="left")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--board", default="helm_mmlu"); ap.add_argument("--B", type=float, default=10.0)
    ap.add_argument("--incumbent", default="own")
    ap.add_argument("--target-a"); ap.add_argument("--target-b")
    a = ap.parse_args()
    style.apply()
    fr, p = common.load(a.results, "frontier")
    fr = fr[(fr.board == a.board) & (fr.incumbent == a.incumbent) & np.isclose(fr.B, a.B)]
    rules = [r for r in DRAWN if r in set(fr.rule)]
    ta, tb, ks = pick(fr, rules)
    ta, tb = a.target_a or ta, a.target_b or tb
    m = int(fr.k.max())
    targets = [t for t in (ta, tb) if t is not None]
    fig, axes = plt.subplots(1, len(targets), figsize=style.size("full", 0.36), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, t, tag in zip(axes, targets, "ab"):
        g = fr[fr.model == t]
        panel(ax, g, rules, f"({tag}) {t}\nofficial rank {int(g.rank_official.iloc[0])}", a.B, m)
    axes[0].set_ylabel("least total boost (points)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=len(rules), loc="lower center", bbox_to_anchor=(0.5, -0.12),
               columnspacing=0.9, handlelength=1.8)
    relayout = lambda: fig.tight_layout(h_pad=0.3, w_pad=0.6)
    relayout()
    note = (f"board={a.board} B={a.B:g} incumbent={a.incumbent}; (a) representative target "
            f"(closest to the board median k* per rule, k*>0 for all drawn rules), (b) target with the "
            f"largest k*(median)-k*(mean) among targets with k*(mean)<=k*(median); n candidates={len(ks)}"
            if not (a.target_a or a.target_b) else f"targets given: {ta}, {tb}")
    common.save_fig(fig, a.out, "fig1_teaser", [p], note=note, relayout=relayout)
    print(note, ta, tb)


if __name__ == "__main__":
    main()
