"""Fig. 2 (C3): width ratio (cross-fitted isotonic / PPI++ ppi-python) and coverage vs n, at N/n in {1, 10, 100}.
Synthetic scenarios (E2, exact truth) and two real pools (E3). Open markers = the cell's MC coverage interval excludes 0.95; faded markers = finite-population demonstrations (fp_demo), shown, not ranked.
Reads code/results/coverage_width.csv; writes fig2_crossover.pdf."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig2_crossover.pdf")
figsize = S.apply(S.TEXT_WIDTH, ratio=0.66)
fig, ax = plt.subplots(2, 3, figsize=figsize, sharex=True, gridspec_kw=dict(hspace=0.12, wspace=0.28))

c = pd.read_csv(os.path.join(res, "coverage_width.csv"))
c = c[c.interval_type == "wald"]
# (experiment, scenario or dataset, label, marker, linestyle)
SERIES = [("E2", "linear_bin", "synthetic, $D{=}0$", "o", "-"),
          ("E2", "step_bin_s1", "synthetic, $D/\\mathrm{E\\,Var}{=}0.39$", "s", "-"),
          ("E2", "step_cont_s0.1_a1", "synthetic, $D/\\mathrm{E\\,Var}{=}3.5$", "D", "-"),
          ("E3", "gene_expression", "gene expression", "^", "--"),
          ("E3", "census_income", "census income", "v", "--")]
ISO, PP = S.look("isotonic_xfit"), S.look("ppipp")
for j, r in enumerate([1, 10, 100]):
    top, bot = ax[0, j], ax[1, j]
    S.ratio_axis_decor(top); S.nominal_decor(bot)
    for exp, key, lab, mk, ls in SERIES:
        col = "dataset" if exp == "E3" else "scenario"
        g = c[(c.experiment == exp) & (c[col] == key) & (c.N_over_n == r)]
        iso = g[g.method == "isotonic_xfit"].sort_values("n")
        pp = g[g.method == "ppipp"].sort_values("n")
        if iso.empty: continue
        top.plot(iso.n, iso.width_ratio_vs_ppipp, ls=ls, color=ISO["color"], lw=0.9, zorder=2)
        fp = iso.fp_demo.fillna(False).values.astype(bool) if "fp_demo" in iso else np.zeros(len(iso), bool)
        ok = S.covers(iso.coverage_lo, iso.coverage_hi).values & ~fp
        for sel, filled, al in ((ok, True, 1), (~ok & ~fp, False, 1), (fp, True, 0.3)):
            if sel.any():
                top.plot(iso.n[sel], iso.width_ratio_vs_ppipp[sel], mk, ms=3.6, mfc=ISO["color"] if filled else "white",
                         mec=ISO["color"], mew=0.9, alpha=al, zorder=3)
        bot.plot(pp.n, pp.coverage, ls=ls, color=PP["color"], lw=0.7, alpha=0.7, zorder=1)
        bot.plot(iso.n, iso.coverage, ls=ls, color=ISO["color"], lw=0.9, zorder=2)
        for sel, filled, al in ((ok, True, 1), (~ok & ~fp, False, 1), (fp, True, 0.3)):
            if sel.any():
                bot.plot(iso.n[sel], iso.coverage[sel], mk, ms=3.6, mfc=ISO["color"] if filled else "white",
                         mec=ISO["color"], mew=0.9, alpha=al, zorder=3)
    top.set_xscale("log"); bot.set_xscale("log")
    top.set_ylim(0.45, 1.2); bot.set_ylim(0.78, 1.0)
    top.set_title(f"$N/n={r}$" if r != 100 else "$N/n=100$", pad=3)
    bot.set_xlabel("labeled $n$")
    bot.set_xticks([30, 100, 300, 1000]); bot.set_xticklabels(["30", "100", "300", "1000"]); bot.minorticks_off()
    top.tick_params(labelbottom=False)
    if j == 0:
        top.set_ylabel("width ratio vs PPI++")
        bot.set_ylabel("coverage (nominal 0.95)")
    else:
        top.tick_params(labelleft=False) if False else None
ax[0, 0].text(-0.28, 1.08, "(a)", transform=ax[0, 0].transAxes, fontweight="bold")
ax[1, 0].text(-0.28, 1.02, "(b)", transform=ax[1, 0].transAxes, fontweight="bold")
h = [Line2D([], [], marker=mk, ls=ls, color=ISO["color"], ms=4, lw=0.9, label=lab) for _, _, lab, mk, ls in SERIES]
h += [Line2D([], [], color=PP["color"], lw=0.8, label="PPI++ coverage (same series)"),
      Line2D([], [], marker="o", ls="", color=ISO["color"], alpha=0.3, ms=4, label="finite-pop. demo (not ranked)")]
fig.legend(handles=h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.15), columnspacing=1.2, handletextpad=0.4)
S.check_min_font(fig)
fig.savefig(out)
print("wrote", out)
