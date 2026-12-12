"""Fig. 3 (claims C0 and C3), synthetic cells.

(a) C0: pooled test coverage of every split-conformal score in every redraw (n_cal = 500,
    n_test = 20 000; Mondrian methods excluded, the band does not apply) against the exact
    Beta-binomial null law (curve) and its 99 % band (shaded), as computed by experiment-repo.
(b) C3: what a conditional-coverage fix buys and costs. For every (cell with an oracle,
    fix) the fix's worst-stratum gap (max over four stratifications of 1 - alpha minus
    the minimum tercile coverage) is compared with its base score's; the x axis is the
    change in log-volume under Lebesgue measure (= change in regret: the oracle is the same).
    Fixes: dispersion-normalised and Mondrian versions of L2 and of the ILR-L2 (Aitchison)
    ball. Paired per-redraw means and bootstrap 95 % intervals over redraws are those of
    experiment-repo's fix_cost_synth.csv.
Usage: python figures/fig3_coverage.py RESULTS_DIR OUTDIR
"""
import sys
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style, common

results, out = sys.argv[1], sys.argv[2]
style.apply(exact_width=True)
cov = common.read(results, "coverage_synth.csv")
strata = common.read(results, "strata_synth.csv",
                     usecols=["dataset", "seed_cal", "method", "worst_gap", "strata_code", "gap"])
vol = common.read(results, "volume_synth.csv",
                  usecols=["dataset", "seed_cal", "method", "log_vol_lebesgue", "log_vol_oracle_lebesgue"])
meths = common.read(results, "methods.csv")

fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.WIDTH_FULL_IN, 2.05),
                             gridspec_kw={"width_ratios": [1, 1.15]})

# (a) null law
c = cov[cov.band_applies & (cov.n_cal == 500)]
n, nt, alpha = 500, int(c.n_test.iloc[0]), 0.1
l = np.floor((n + 1) * alpha)                 # split-conformal rank, as in the table's band_mean
grid = np.linspace(0.84, 0.95, 400)
# coverage given the calibration set ~ Beta(n+1-l, l); test coverage is Binomial(nt, .)/nt of it.
# for nt >> n the Beta-binomial is close to its Beta limit; draw the exact Beta-binomial pmf
k = np.arange(int(0.84 * nt), int(0.95 * nt) + 1)
pmf = stats.betabinom.pmf(k, nt, n + 1 - l, l) * nt     # density per unit coverage
ax.hist(c.coverage, bins=np.linspace(0.84, 0.95, 56), density=True, color="#bbbbbb", lw=0)
ax.plot(k / nt, pmf, color="k", lw=1.0)
lo, hi = c.band_lo99.iloc[0], c.band_hi99.iloc[0]
ax.axvspan(lo, hi, color="#0072B2", alpha=0.10, lw=0)
ax.axvline(1 - alpha, color="k", lw=0.5, ls=":")
ax.set_xlim(0.855, 0.945)
ax.set_xlabel("pooled test coverage per run")
ax.set_ylabel("density")
inside = c.in_band99.mean()
ax.text(0.03, 0.95, f"{len(c):,} runs\n{c.method.nunique()} scores\n"
        f"{c.dataset.nunique()} cells\n{100*inside:.1f}% in the\n99% band", transform=ax.transAxes,
        va="top", fontsize=style.MIN_PT)
ax.set_title("(a) coverage against its exact null law", loc="left")

# (b) gap reduction vs efficiency cost: paired per-redraw changes, aggregated by experiment-repo
fc = common.read(results, "fix_cost_synth.csv")
fc = fc[fc.base.isin(["L2", "ilrL2"]) & fc.fixed.str.endswith(("_n", "_m")) & (fc.n_redraws >= 5)]
fc = fc[np.isfinite(fc.d_regret_lebesgue_mean)]
r = common.pd.DataFrame({
    "base": fc.base, "fix": fc.fixed, "dataset": fc.dataset, "n": fc.n_redraws,
    "dgap": -fc.d_worst_gap_mean, "dgap_lo": -fc.d_worst_gap_ci_hi, "dgap_hi": -fc.d_worst_gap_ci_lo,
    "dvol": fc.d_regret_lebesgue_mean, "dvol_lo": fc.d_regret_lebesgue_ci_lo,
    "dvol_hi": fc.d_regret_lebesgue_ci_hi})
for (base, fix), g in r.groupby(["base", "fix"]):
    filled = fix.endswith("_n")
    mk = "D" if filled else "P"
    col = style.FAMILY["metric"] if base == "L2" else style.FAMILY["log-ratio"]
    bx.errorbar(g.dvol, g.dgap, xerr=[g.dvol - g.dvol_lo, g.dvol_hi - g.dvol],
                yerr=[g.dgap - g.dgap_lo, g.dgap_hi - g.dgap], fmt="none", ecolor=col,
                elinewidth=0.4, alpha=0.4, zorder=2)
    bx.plot(g.dvol, g.dgap, mk, color=col, ms=3.8, alpha=0.8, mec="none", ls="none", zorder=3)
bx.axhline(0, color="k", lw=0.5); bx.axvline(0, color="k", lw=0.5)
bx.set_xlabel("$\\Delta$ log-volume of the fix, Lebesgue (nats; $>0$ = larger)")
bx.set_ylabel("worst-stratum gap removed (base $-$ fix)")
bx.set_title("(b) what a conditional-coverage fix buys and costs", loc="left")
h = [plt.Line2D([], [], marker="D", color=style.FAMILY["metric"], ls="none", ms=4.5, label="L2, norm."),
     plt.Line2D([], [], marker="P", color=style.FAMILY["metric"], ls="none", ms=4.5, label="L2, Mond."),
     plt.Line2D([], [], marker="D", color=style.FAMILY["log-ratio"], ls="none", ms=4.5, label="ILR-L2, norm."),
     plt.Line2D([], [], marker="P", color=style.FAMILY["log-ratio"], ls="none", ms=4.5, label="ILR-L2, Mond.")]
bx.legend(handles=h, loc="lower left", frameon=False, fontsize=style.MIN_PT, handletextpad=0.2,
          borderaxespad=0.1)
bx.grid(True)
fig.tight_layout(w_pad=1.0)
fig.savefig(f"{out}/fig3_coverage.pdf")
common.sidecar(f"{out}/fig3_coverage", results,
               ["coverage_synth.csv", "fix_cost_synth.csv"],
               {"panel_a": {"runs": int(len(c)), "scores": int(c.method.nunique()),
                            "cells": int(c.dataset.nunique()), "frac_in_band99": float(inside),
                            "band99": [float(lo), float(hi)], "n_cal": n, "n_test": nt},
                "panel_b": {"points": int(len(r)), "min_redraws_per_point": int(r.n.min()),
                            "excluded": "external methods (mahal_n, *_gcc) and cells with fewer than 5 redraws"}})
