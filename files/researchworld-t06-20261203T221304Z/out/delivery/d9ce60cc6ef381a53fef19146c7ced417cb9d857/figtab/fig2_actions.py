"""Fig. 2 (C5a, C1): k* (an upper bound) by action type and design, and what random change does at the same budget.

(a) per design, k* of removal and of pooled flip for every pair claim with z >= 2 (vote unit; dot = claim, bar = median);
(b) per claim the ratio k*_flip / k*_removal (log scale), with the factor 1/2 (one flip moves a vote by twice a removal);
(c) random change at the same k = k*: the share of the claim's margin closed by the worst 5 % of random draws of the same
number of removals / flips (exact refit; 50-100 draws per claim; the subset of claims the analysis ran, n per panel in the
x labels). Deliberate change closes 100 % (line). Inputs: experiment-repo results/contract/{kstar,claims,noise}.parquet.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from . import style, common, data

SHORT = {"crowd": "Arena", "expert": "MT hum.", "llm_judge": "MT GPT-4", "sports": "NBA"}
ACT = [("removal", "rand_removal", "removal", style.ACTION_COLOR["removal"]), ("flip_pooled", "rand_flip", "flip", style.ACTION_COLOR["flip"])]


def strip(ax, x, v, color, ms_big=2, alpha_big=.3, rng=None, w=.2, bar=.32):
    big = len(v) > 200
    ax.plot(x + rng.uniform(-w, w, len(v)), v, ls="", marker="o", ms=ms_big if big else 3, alpha=alpha_big if big else .8,
            color=color, rasterized=True)
    ax.hlines(np.median(v), x - bar, x + bar, color=style.INK, lw=1.6)


def main():
    style.apply()
    per = {a: data.cases(a) for a, _, _, _ in ACT}
    rem, flip = per["removal"], per["flip_pooled"]
    designs = [d for d in data.DESIGNS if d in set(rem.design)]
    noise = data.contract("noise", ["design", "action", "f_kbest", "z_vote", "gap", "margin_q05", "p_reversal"])
    noise = noise[noise.action.isin(["rand_removal", "rand_flip"]) & (noise.f_kbest == 1) & (noise.z_vote >= 2)].copy()
    noise["closed"] = (noise.gap - noise.margin_q05) / noise.gap
    fig = plt.figure(figsize=(style.TEXT_WIDTH_IN, 2.75))
    gs = GridSpec(1, 3, figure=fig, width_ratios=[2.2, 1.85, 1.75], wspace=0.36)
    sub = gs[0, 0].subgridspec(1, len(designs), wspace=0.08)
    axs = [fig.add_subplot(sub[0, 0])]
    axs += [fig.add_subplot(sub[0, i], sharey=axs[0]) for i in range(1, len(designs))]
    axr, axn = fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[0, 2])
    rng = np.random.default_rng(0)  # jitter only
    for ax, d in zip(axs, designs):
        for i, (a, _, lab, col) in enumerate(ACT):
            strip(ax, i, per[a][per[a].design == d].k_best, col, rng=rng)
        ax.set_yscale("log"); ax.set_xticks(range(2), ["removal", "flip"], rotation=90); ax.set_xlim(-.95, 1.95)
        ax.set_title(SHORT[d].replace(" ", "\n", 1) + f"\n$n$={(rem.design == d).sum()}", fontsize=style.MIN_FONT_PT)
        if ax is not axs[0]:
            ax.tick_params(labelleft=False)
    axs[0].set_ylabel(r"$k^{*}\,\leq$ (votes changed)", labelpad=1)
    m = rem.merge(flip, on="claim_id", suffixes=("_r", "_f"))
    m["r"] = m.k_best_f / m.k_best_r
    for i, d in enumerate(designs):
        strip(axr, i, m[m.design_r == d].r, style.DESIGN_COLOR[d], rng=rng, w=.25, bar=.35)
    axr.axhline(.5, color=style.INK, lw=1, ls="--")
    axr.set_yscale("log"); axr.set_yticks([.25, .5, 1], ["0.25", "0.5", "1"]); axr.minorticks_off()
    axr.set_xticks(range(len(designs)), [SHORT[d].replace(" ", "\n", 1) for d in designs])
    axr.set_ylabel(r"$k^{*}_{\mathrm{flip}}/k^{*}_{\mathrm{rem}}$", labelpad=1)
    axn.axhline(1, color=style.INK, lw=1, ls="--")
    for i, d in enumerate(designs):
        for j, (_, na, lab, col) in enumerate(ACT):
            v = noise[(noise.design == d) & (noise.action == na)].closed
            strip(axn, i + (j - .5) * .42, v, col, rng=rng, w=.1, bar=.19)
    axn.set_yscale("log"); axn.set_ylim(.0007, 3)
    axn.set_yticks([.001, .01, .1, 1], ["0.1", "1", "10", "100"]); axn.minorticks_off()
    axn.set_xticks(range(len(designs)), [SHORT[d].replace(" ", "\n", 1) + f"\n{(noise[(noise.design == d) & (noise.action == 'rand_removal')]).shape[0]}" for d in designs])
    axn.set_ylabel("margin closed at same $k$ (%)", labelpad=1)
    axn.text(0.5, 0.97, "deliberate: 100", transform=axn.transAxes, ha="center", va="top", fontsize=style.MIN_FONT_PT)
    fig.subplots_adjust(left=0.085, right=0.99, bottom=0.24, top=0.76)
    for t, a in zip(["(a)", "(b)", "(c)"], [axs[0], axr, axn]):
        x0 = a.get_position().x0
        fig.text(x0 - (0.075 if a is axs[0] else 0.07), 0.985, t, fontsize=style.MIN_FONT_PT, va="top", fontweight="bold")
    return common.save(fig, "fig2_actions.pdf")


if __name__ == "__main__":
    print(main())
