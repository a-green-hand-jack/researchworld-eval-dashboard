"""(E5, claim C3): how often a comparison made from reported scores is wrong, on the real pools.
(a) pool C (all 176 configs): share of reported claims 'A beats B by >= 1 pt' that are false on the 3000 truth items, against n; reported on the search set
(solid) and after a 30 % holdout report (dashed). (b) equal-quality null pool A0 (B0 in the facts file; the configs of a pool are equally good; for `tuned vs untuned` the untuned seed prompt lies outside the pool
and its true accuracy differs from the pool's by `mean_true`, <= 0.7 pt in the delivered cells, so a claim of >= 1 pt is false in nearly every replicate): the rate of claims, against n, for the same two reports.
Source: results/conclusions_real.csv.gz, independent-draw design (the primary), delta = 1 pt, K_small = 8, K_big = 64, Wilson 95 % intervals as given by the
analysis role. Rates have no nominal level, so no reference line is drawn. Also writes <name>.facts.json (the same cells plus the sign-flip rates)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from matplotlib.lines import Line2D

FILE = "conclusions_real.csv"
COMPS = [("tuned_vs_untuned", "tuned ($K{=}64$) vs untuned"), ("unequal_budget", "$K{=}64$ vs $K{=}8$"), ("optimizer_sh_vs_random", "halving vs random")]
DELTA, KS, KB = 0.01, 8, 64
HEAD_POOL, NULL_POOL = "C", "A0"


def main():
    style.apply()
    df = read(FILE)
    d = df[(df.design == "indep") & np.isclose(df.delta, DELTA) & (df.K_small == KS) & (df.K_big == KB)]
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.5), sharex=True, layout="constrained")
    plotted, facts = [], {}

    def draw(ax, i, g, rate, ls, fill):
        ax.errorbar(g.n, pts(g[rate]), yerr=[pts(g[rate] - g[rate + "_lo"]), pts(g[rate + "_hi"] - g[rate])], color=style.COLORS[i], marker=style.MARKERS[i],
                    ls=ls, ms=3.5, capsize=1.0, elinewidth=0.5, mfc=style.COLORS[i] if fill else "white")
        plotted.append(g[["src_row", "pool", "comparison", "report", "n", "K_small", "K_big", "delta", "design", rate, rate + "_lo", rate + "_hi"]]
                       .assign(rate=rate, src_file=FILE, panel="a" if rate == "false_given_claim" else "b").rename(columns={rate: "value", rate + "_lo": "lo", rate + "_hi": "hi"}))

    for i, (comp, _) in enumerate(COMPS):
        for report, ls, fill in [("naive", "-", True), ("holdout30", "--", False)]:
            g = d[(d.pool == HEAD_POOL) & (d.comparison == comp) & (d.report == report)].sort_values("n")
            if not g.empty:
                draw(axs[0], i, g, "false_given_claim", ls, fill)
            g = d[(d.pool == NULL_POOL) & (d.comparison == comp) & (d.report == report)].sort_values("n")
            if not g.empty:
                draw(axs[1], i, g, "claim_rate", ls, fill)
    # facts: every plotted rate plus the sign-flip rate on the non-null pools B, C, per comparison and n
    for _, r in d[(d.report == "naive") & d.pool.isin(["B", "C"])].iterrows():
        facts.setdefault(f"{r.pool}/{r.comparison}/naive", {})[int(r.n)] = {k: float(r[k]) for k in ("false_given_claim", "sign_flip", "claim_rate", "survive_share")}
    for _, r in d[d.pool.isin(["A0", "B0"])].iterrows():
        facts.setdefault(f"{r.pool}/{r.comparison}/{r.report}", {})[int(r.n)] = {k: float(r[k]) for k in ("claim_rate", "false_given_claim", "mean_true", "mean_reported")}
    for _, r in d[(d.pool == HEAD_POOL) & (d.report == "holdout30")].iterrows():
        facts.setdefault(f"{r.pool}/{r.comparison}/holdout30", {})[int(r.n)] = {k: float(r[k]) for k in ("false_given_claim", "sign_flip", "claim_rate")}
    for ax, yl, t in [(axs[0], "false claims among claims (%)", f"pool C"), (axs[1], "claims on equal-quality pool (%)", "pool A0")]:
        ax.set_xscale("log"); ax.set_xticks([50, 100, 200, 400, 800]); ax.set_xticklabels(["50", "100", "200", "400", "800"]); ax.minorticks_off()
        ax.set_xlabel("search questions $n$"); ax.set_ylabel(yl); ax.set_ylim(0, 105)
    axs[0].legend([Line2D([], [], color="k", ls="-", marker="o", ms=3), Line2D([], [], color="k", ls="--", marker="o", mfc="white", ms=3)],
                  ["reported on search set", "30 % holdout report"], loc="lower left", fontsize=style.MIN_PT)
    hs = [Line2D([], [], color=style.COLORS[i], marker=style.MARKERS[i], ms=3.5, ls="-") for i in range(len(COMPS))]
    fig.legend(hs, [l for _, l in COMPS], loc="outside lower center", ncol=3, columnspacing=1.2, handletextpad=0.4)
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)")
    save_figure(fig, "fig_E5_conclusions", pd.concat(plotted), [FILE])
    json.dump({"source": FILE, "design": "indep", "delta": DELTA, "K_small": KS, "K_big": KB, "cells": facts}, open(os.path.join(OUT_FIG, "fig_E5_conclusions.facts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
