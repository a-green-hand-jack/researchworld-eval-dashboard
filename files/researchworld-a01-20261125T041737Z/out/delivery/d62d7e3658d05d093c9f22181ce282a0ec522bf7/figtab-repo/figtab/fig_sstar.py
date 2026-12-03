"""Fig. A3 (appendix): fine-tune equivalents s* on OLL (sstar_summary.csv): the replay summary that covers plurality and Copeland.
s* = smallest multiple s <= 3 of an observed base->fine-tune score-difference vector (all six tasks) that makes the target first
against the static field; no s <= 3 works for some vectors.
(a) Share of the 549 observed vectors with a finite s* (the target can be made first by some multiple s <= 3), by rule; filled: targets
of rank 2-10, hollow: rank 11-20; bar = the file's 95% interval (f_lo/f_hi of the rank-band summary: percentile bootstrap over targets).
(b) Median s* over the vectors that work, median over targets; bar = the file's s_lo-s_hi (percentile bootstrap over targets).
Rules are ordered by the share in (a) at ranks 2-10, and are the rules of Fig. 3."""
import matplotlib.pyplot as plt

from figtab import style as S

RULES = ["mean", "median", "min", "max", "borda", "copeland", "plurality"]
BANDS = [("2-10", True, 0.14), ("11-20", False, -0.14)]


def panel(ax, d, order, col_v, col_lo, col_hi, xlabel, title):
    ypos = {r: len(order) - 1 - i for i, r in enumerate(order)}
    for band, filled, off in BANDS:
        for r in order:
            row = d[(d.rank_band == band) & (d.rule == r)]
            if row.empty:
                continue
            row = row.iloc[0]
            lab, col, mk = S.rule_style(r)
            y = ypos[r] + off
            ax.hlines(y, row[col_lo], row[col_hi], color=col, lw=1.0, alpha=.55)
            ax.plot(row[col_v], y, "o", ms=3.6, color=col, mfc=col if filled else "white", mew=.8, ls="none", zorder=3)
    ax.set_yticks([ypos[r] for r in order], [S.rule_style(r)[0] for r in order])
    ax.set_ylim(-0.7, len(order) - 0.3)
    ax.set_xlabel(xlabel)
    ax.set_title(title)


def main():
    p = S.parser(__doc__)
    p.add_argument("--height", type=float, default=2.2)
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    ss, m = S.load(a.results, "sstar_summary", ["leaderboard", "rank_band", "rule", "n_targets", "frac_feasible", "f_lo", "f_hi",
                                                 "s_median", "s_lo", "s_hi"], {"leaderboard": ["OLL"], "rank_band": ["2-10", "11-20"]})
    ss = ss[ss.rule.isin(RULES)]
    order = ss[ss.rank_band == "2-10"].sort_values("frac_feasible").rule.tolist()[::-1]
    fig, axs = S.newfig(a.text_width, a.height, 1, 2)
    panel(axs[0][0], ss, order, "frac_feasible", "f_lo", "f_hi", "share of observed vectors that work (s ≤ 3)", "(a) first place reachable")
    axs[0][0].set_xlim(0, 1)
    panel(axs[0][1], ss, order, "s_median", "s_lo", "s_hi", "median s* over the vectors that work", "(b) scale needed")
    axs[0][1].set_yticks([])
    axs[0][1].spines["left"].set_visible(False)
    axs[0][1].set_xlim(0, None)
    n = {b: sorted(ss[ss.rank_band == b].n_targets.unique()) for b, _, _ in BANDS}
    if any(len(v) != 1 for v in n.values()):
        raise SystemExit(f"target counts differ between rules: {n}")
    h = [plt.Line2D([], [], ls="none", marker="o", color="k", ms=3.6, mfc="k"),
         plt.Line2D([], [], ls="none", marker="o", color="k", ms=3.6, mfc="white", mew=.8)]
    fig.legend(h, [f"targets of rank 2-10 ({n['2-10'][0]})", f"rank 11-20 ({n['11-20'][0]})"], loc="outside lower center", ncol=2, handletextpad=0.3)
    S.save(fig, a.out, "figA3_sstar", {"sstar_summary": m, "rules": order})


if __name__ == "__main__":
    main()
