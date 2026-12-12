"""Fig. 1 (C1): one real Arena claim; noise and deliberate change on one axis of k.

Input: results/curves_fig1.csv (experiment-repo): claim arena55k | gpt-4-0314 > gpt-4-0613 (adjacent pair, z = 3.24, N = 57,477).
Margin = theta_i - theta_j after exact refit at k changes. Random change: mean and 5-95 % band over 100 draws; greedy and
one-shot: exact refit at every plotted k. Dotted lines: the margin at which the bootstrap 95 % interval of the gap contains
zero (1.96 SE of the gap) and at which the two models' own 95 % intervals just overlap (1.96 (SE_i + SE_j)).
"""
import matplotlib.pyplot as plt
from . import style, common, data

NOISE = "#7F7F7F"
SPEC = [("oneshot", "one-shot (top-$k$ influences)", "--"), ("greedy", "greedy, exact refit", "-")]


def main():
    style.apply()
    d = data.load("curves_fig1.csv", ["dataset", "i", "j", "gap", "se_vote", "z_vote", "N", "margin_ci_nonoverlap_individual",
                                      "margin_ci_excludes_zero_gap", "action", "k", "margin_mean", "margin_q05", "margin_q95"])
    r = d.iloc[0]
    fig, axs = plt.subplots(1, 2, figsize=(4.4, 2.5), sharey=True)
    for ax, fam, col, title in zip(axs, ["removal", "flip"], [style.ACTION_COLOR["removal"], style.ACTION_COLOR["flip"]],
                                   ["(a) remove $k$ votes", "(b) flip $k$ votes"]):
        g = d[d.action == "rand_" + fam].sort_values("k")
        ax.fill_between(g.k, g.margin_q05, g.margin_q95, color=NOISE, alpha=.35, lw=0)
        ax.plot(g.k, g.margin_mean, color=NOISE, lw=1.4, label="random (mean, 5–95 %)")
        for kind, lab, ls in SPEC:
            h = d[d.action == f"{kind}_{fam}"].sort_values("k")
            ax.plot(h.k, h.margin_mean, color=col, ls=ls, lw=1.6, label=lab)
        gr = d[d.action == f"greedy_{fam}"]
        kb = gr[gr.margin_mean <= 0].k.min()
        ax.plot([kb], [0], marker="o", color=col, ms=5, zorder=5)
        ax.annotate(f"$k^{{*}}\\leq{kb:.0f}$", (kb, 0), xytext=(5, 6), textcoords="offset points", ha="left", fontsize=style.MIN_FONT_PT)
        ax.axhline(0, color=style.INK, lw=.8)
        ax.axhline(r.margin_ci_excludes_zero_gap, color=style.INK, lw=.8, ls=":")
        ax.axhline(r.margin_ci_nonoverlap_individual, color=style.INK, lw=.8, ls=":")
        ax.set_xlabel("votes changed $k$", labelpad=1); ax.set_title(title, loc="left", fontsize=style.MIN_FONT_PT, pad=3)
        ax.set_xlim(0, 270 if fam == "removal" else 135)
        ax.set_ylim(-0.115, 0.13)
    axs[0].set_ylabel("margin $\\hat\\theta_i-\\hat\\theta_j$\n(BT scale)", labelpad=1)
    axs[1].text(0.98, r.margin_ci_nonoverlap_individual + .004, "model CIs just overlap", ha="right", va="bottom", fontsize=style.MIN_FONT_PT, transform=axs[1].get_yaxis_transform())
    axs[1].text(0.98, r.margin_ci_excludes_zero_gap - .004, "CI of the gap reaches 0", ha="right", va="top", fontsize=style.MIN_FONT_PT, transform=axs[1].get_yaxis_transform())
    axs[1].text(0.98, -.004, "claim reversed", ha="right", va="top", fontsize=style.MIN_FONT_PT, transform=axs[1].get_yaxis_transform())
    hs, ls = axs[0].get_legend_handles_labels()
    fig.legend(hs, ls, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0), handlelength=2.0, columnspacing=1.2)
    fig.subplots_adjust(left=0.15, right=0.985, top=0.91, bottom=0.37, wspace=0.06)
    return common.save(fig, "fig1_yardstick.pdf")


if __name__ == "__main__":
    print(main())
