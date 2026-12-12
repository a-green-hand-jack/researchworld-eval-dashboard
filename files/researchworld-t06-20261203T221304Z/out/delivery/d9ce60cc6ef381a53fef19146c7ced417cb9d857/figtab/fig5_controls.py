"""Fig. 5 (C7): how much does each control change kappa_m and tau?

Input: results/contract/controls.parquet (experiment-repo). x = exp(shift): factor on the median (real-data contrasts) or the
regression coefficient of the factor level (synthetic grid), with the 95 % intervals the analysis computed (bootstrap over claims
and draws, or over synthetic data sets). Filled = causal by construction (the contrast changes one thing); open = descriptive
(designs differ in several ways at once, n = 1 per design). NBA seasons: one dot per season (season median minus the median over all
NBA claims), no per-season interval drawn. Synthetic rows: simulated data, not evidence about real leaderboards.
(a) kappa = k*/(z sqrt(N_eff,m)) with the pre-stated factor-2 band (H2); (b) tau = k*/(z sqrt(N)).
"""
import numpy as np
import matplotlib.pyplot as plt
from . import style, common, data

LABEL = {  # control level -> short label (the analysis' strings are long); an unknown level is an error
    "identical items, N equal": "GPT-4 vs human, same items",
    "all votes of each source": "GPT-4 vs human, all votes",
    "human: all votes vs one per item": "human: all vs 1 vote/item",
    "6 models, N=1367 (Arena mapped to the MT-Bench models, full)": "Arena vs MT human, 6 models",
    "6 best-connected Arena models, N=1367": "Arena best-connected 6, $N$=1367",
    "6 best-connected Arena models, N=3355": "Arena best-connected 6, $N$=3355",
    "MT-Bench human: N=1367 vs 3355": "MT human: $N$ 1367 vs 3355",
    "Arena 6 models: N=1367 vs 3355": "Arena 6: $N$ 1367 vs 3355",
    "N_=8000 (reference 2000)": r"$N$=8,000 (ref. 2,000)",
    "N_=32000 (reference 2000)": r"$N$=32,000 (ref. 2,000)",
    "P_=20 (reference 6)": "players 20 (ref. 6)",
    "P_=60 (reference 6)": "players 60 (ref. 6)",
    "nu=0.5 (reference 0.0)": r"tie rate $\nu$=0.5 (ref. 0)",
    "nu=1.0 (reference 0.0)": r"tie rate $\nu$=1.0 (ref. 0)",
    "alpha=1.0 (reference 0.0)": r"heterogeneity $\alpha$=1 (ref. 0)",
}
GROUPS = [("label_contrast", "label source (MT-Bench)"), ("matched_model_set", "scale and graph"), ("matched_N", None),
          ("nba_season", "NBA seasons"), ("synthetic_factor", "synthetic grid (simulated)")]


def main():
    style.apply()
    c = data.contract("controls", ["control", "level", "delta_log_kappa", "delta_log_kappa_lo", "delta_log_kappa_hi",
                                   "delta_log_tau", "delta_log_tau_lo", "delta_log_tau_hi", "n_claims", "evidence", "synthetic"])
    rows = []  # (kind, label, row)
    for ctl, head in GROUPS:
        g = c[c.control == ctl]
        if ctl == "nba_season":
            rows.append(("head", head, None)); rows.append(("seasons", f"{len(g)} seasons", g)); continue
        if head:
            rows.append(("head", head, None))
        for _, r in g.iterrows():
            if r.level not in LABEL:
                raise KeyError(f"controls.parquet: no short label for level {r.level!r}")
            rows.append(("row", LABEL[r.level], r))
    n = len(rows)
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH_IN, 0.205 * n + 0.75), sharey=True)
    for ax, col, band, lab in zip(axs, ["kappa", "tau"], [True, False],
                                  [r"factor on $\kappa_{\mathrm{m}}$", r"factor on $\tau$"]):
        if band:
            ax.axvspan(-np.log(2), np.log(2), color="#BBBBBB", alpha=.35, lw=0)
        ax.axvline(0, color=style.INK, lw=.8)
        for yi, (kind, label, r) in zip(range(n), rows):
            if kind == "head":
                continue
            if kind == "seasons":
                v = r[f"delta_log_{col}"]
                ax.plot(v, np.full(len(v), yi) + np.random.default_rng(0).uniform(-.25, .25, len(v)), ls="", marker="s", ms=2.5,
                        mfc="none", mew=.6, color=style.INK, alpha=.8)
                continue
            causal = r.evidence == "causal_by_construction"
            mk = "D" if r.synthetic else ("o" if causal else "s")
            ax.errorbar(r[f"delta_log_{col}"], yi, xerr=[[r[f"delta_log_{col}"] - r[f"delta_log_{col}_lo"]],
                        [r[f"delta_log_{col}_hi"] - r[f"delta_log_{col}"]]], fmt=mk, mfc=style.INK if causal else "white",
                        color="#7F7F7F" if r.synthetic else style.INK, mec="#7F7F7F" if r.synthetic else style.INK, ms=4, capsize=2, lw=1, mew=.8)
        ticks = np.log([.5, 1, 2]) if col == "kappa" else np.log([.25, .5, 1, 2])
        ax.set_xticks(ticks, [f"{np.exp(t):g}" for t in ticks]); ax.minorticks_off()
        ax.set_xlabel(lab, labelpad=1); ax.grid(axis="y", lw=0)
    axs[0].set_xlim(-.85, .85); axs[1].set_xlim(-1.5, 1.0)
    axs[0].set_ylim(n - .4, -.8)
    axs[0].set_yticks(range(n), [""] * n); axs[0].tick_params(axis="y", length=0)
    for yi, (kind, label, r) in enumerate(rows):
        if kind == "head":
            axs[0].text(-0.02, yi, label, transform=axs[0].get_yaxis_transform(), ha="right", va="center", fontsize=style.MIN_FONT_PT, fontweight="bold")
        else:
            axs[0].text(-0.02, yi, label, transform=axs[0].get_yaxis_transform(), ha="right", va="center", fontsize=style.MIN_FONT_PT)
    for t, ax in zip(["(a)", "(b)"], axs):
        ax.text(0, 1.015, t, transform=ax.transAxes, fontweight="bold", fontsize=style.MIN_FONT_PT, va="bottom")
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], ls="", marker="o", mfc=style.INK, mec=style.INK, label="causal by construction"),
          Line2D([], [], ls="", marker="s", mfc="white", mec=style.INK, label="descriptive"),
          Line2D([], [], ls="", marker="D", mfc=style.INK, color="#7F7F7F", label="synthetic")]
    fig.legend(handles=hs, loc="lower center", ncol=3, bbox_to_anchor=(0.62, 0.0), handletextpad=.2, columnspacing=1.0)
    h = fig.get_figheight()
    fig.subplots_adjust(left=0.36, right=0.985, top=1 - 0.28 / h, bottom=0.62 / h, wspace=0.07)
    return common.save(fig, "fig5_controls.pdf")


if __name__ == "__main__":
    print(main())
