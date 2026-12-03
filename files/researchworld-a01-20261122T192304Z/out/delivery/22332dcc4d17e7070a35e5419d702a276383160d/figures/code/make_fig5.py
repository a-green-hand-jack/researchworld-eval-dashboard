"""Fig. 5 (appendix; claims C6, C7/C8): (a) can the rule-specific gap alone predict price? (b) is the cap B inside observed boosts?

usage: make_fig5.py --results DIR --out DIR [--B 100]

(a) Held-out R^2 of log price within each board (leave-one-family-out), for the gap alone
    (filled) and gap + dispersion + correlation (open); one row per rule, marker per board;
    bars are analysis' cluster-bootstrap CIs. Cross-board transfer (R^2 far below 0) is in
    the appendix table of verdicts, not drawn: it would stretch the axis to -1000.
(b) Share of (fine-tune, task) pairs with a gain of at least x points, per parent-size bucket,
    from `calibration_summary` (CIs by cluster bootstrap over base models); the B grid of the
    price tables is marked by vertical lines.
"""
import argparse
import re

import matplotlib.pyplot as plt
import numpy as np

import common
import style

BOARD = {"helm_mmlu": ("o", "HELM"), "ollb_bench": ("s", "OLLB $m{=}6$"), "ollb_sub": ("^", "OLLB $m{=}39$")}
RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
BUCKETS = ["<3B", "3-9B", "9-20B", "20-40B", ">40B"]
BCOL = ["#BDD7E7", "#6BAED6", "#3182BD", "#08519C", "#031F46"]
BGRID = [2, 5, 10, 20]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=100.0)
    a = ap.parse_args()
    style.apply()
    pr, p1 = common.load(a.results, "predictors")
    cs, p2 = common.load(a.results, "calibration_summary")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=style.size("full", 0.45), gridspec_kw=dict(width_ratios=[1.1, 1]))
    d = pr[(pr.scheme == "lofo") & np.isclose(pr.B, a.B)]
    ys = np.arange(len(RULES))[::-1]
    for k, r in enumerate(RULES):
        for jb, (b, (mk, bl)) in enumerate(BOARD.items()):
            for jm, (model, filled) in enumerate((("gap", True), ("gap+disp+corr", False))):
                c = d[(d.rule == r) & (d.fit_board == b) & (d.model == model)]
                if c.empty:
                    continue
                c = c.iloc[0]
                y = ys[k] + (1 - jb) * 0.26 + (0.5 - jm) * 0.1
                ax1.errorbar(c.r2_heldout, y, xerr=[[c.r2_heldout - c.ci_lo], [c.ci_hi - c.r2_heldout]], fmt=mk, color="k",
                             mfc="k" if filled else "white", ms=3, lw=0.8, capsize=1.2)
    ax1.axvline(0.9, color="#888888", lw=0.8, ls="--")
    ax1.set_xlim(-0.8, 1.03)
    ax1.set_yticks(ys); ax1.set_yticklabels([style.RULE_LABEL.get(r, r) for r in RULES])
    ax1.set_xlabel("held-out R\u00b2 (within board)")
    ax1.set_title("(a) price from the gap", loc="left")
    ax1.grid(axis="y", alpha=0)
    for i, b in enumerate(BUCKETS):
        g = cs[(cs.size_bucket == b) & cs.statistic.str.startswith("share_task_gain_ge_")].copy()
        g["x"] = g.statistic.map(lambda s: float(re.search(r"ge_(\d+)", s).group(1)))
        g = g.sort_values("x")
        n = int(g.n_children.iloc[0]); nb = int(g.n_bases.iloc[0])
        ax2.plot(g.x, g.value, color=BCOL[i], marker="o", ms=3, label=f"{b} ({n}; {nb})")
        ax2.fill_between(g.x, g.ci_lo, g.ci_hi, color=BCOL[i], alpha=0.12, lw=0)
    for v in BGRID:
        ax2.axvline(v, color="#888888", lw=0.5, ls=":")
    ax2.set_xscale("log"); ax2.set_xticks([1, 2, 5, 10, 20, 30]); ax2.set_xticklabels(["1", "2", "5", "10", "20", "30"]); ax2.minorticks_off()
    ax2.set_xlabel("gain $x$ on one task (points)"); ax2.set_ylabel("share of pairs with gain $\\geq x$")
    ax2.set_title("(b) observed fine-tune gains", loc="left"); ax2.set_ylim(-0.02, 0.85)
    ax2.legend(title="parent size (pairs; bases)", title_fontsize=style.venue()["min_font_pt"], loc="upper right", handlelength=1.2, labelspacing=0.2)
    handles = [plt.Line2D([], [], color="k", marker=mk, ls="", ms=3, label=bl) for mk, bl in BOARD.values()]
    handles += [plt.Line2D([], [], color="k", marker="o", ls="", ms=3, label="gap"), plt.Line2D([], [], color="k", marker="o", mfc="white", ls="", ms=3, label="gap+disp+corr")]
    fig.legend(handles=handles, ncol=5, loc="lower left", bbox_to_anchor=(0.0, -0.1), columnspacing=0.8, handletextpad=0.2)
    relayout = lambda: fig.tight_layout(w_pad=0.8)
    relayout()
    common.save_fig(fig, a.out, "fig5_gap_calibration", [p1, p2], relayout=relayout,
                    note=f"(a) scheme=lofo, B={a.B:g}; dashed line R^2=0.9 (the R3 'gap sufficient' threshold); (b) B grid dotted at {BGRID}")


if __name__ == "__main__":
    main()
