"""Fig. 1 (C1, C2): (a) measured vs predicted excess variance of PPI++ over V_eff, synthetic;
(b) width ratio (recalibrated / PPI++) vs D/E Var(Y|S): synthetic sweep, ceiling, real datasets marked.
Reads code/results/{synthetic_formula,coverage_width}.csv; writes fig1_ceiling_map.pdf."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig1_ceiling_map.pdf")
figsize = S.apply(S.TEXT_WIDTH, ratio=0.40)
fig, (a, b) = plt.subplots(1, 2, figsize=figsize, gridspec_kw=dict(wspace=0.32))

# ---- (a) formula check: relative excess (divided by V_eff), log-log, non-degenerate cells only
f = pd.read_csv(os.path.join(res, "synthetic_formula.csv"))
f = f[f.D_rel > 1e-6]
RAT = {1: "o", 4: "s", 16: "^"}
lo, hi = 3e-4, 5
for est, filled, colour, lab in [("ppipp", False, S._OI["sky"], "PPI++ (ppi-python)"),
                                 ("ppipp_oracle", True, S._OI["blue"], "PPI++ (oracle $\\lambda$)")]:
    g = f[f.estimator == est]
    for r, mk in RAT.items():
        h = g[g.N_over_n == r]
        x = h.predicted_excess_rel.values
        y = h.measured_excess_rel.values
        v = h.measured_var.values - h.predicted_excess.values  # V_eff estimate (not used for scale)
        # CI of the relative excess: scale the absolute CI by the same factor (excess / excess_rel)
        k = (h.measured_excess_rel / h.measured_excess).values
        yl, yh = np.clip(h.measured_excess_lo.values * k, lo / 10, None), h.measured_excess_hi.values * k
        a.errorbar(x, np.clip(y, lo / 10, None), yerr=[np.clip(y, lo / 10, None) - yl, yh - np.clip(y, lo / 10, None)],
                   fmt=mk, ms=3.6, mfc=colour if filled else "white", mec=colour, ecolor=colour, elinewidth=0.5,
                   capsize=0, mew=0.9, zorder=3 if filled else 2)
a.plot([lo, hi], [lo, hi], color="#444444", lw=0.7, zorder=1)
a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(lo, hi); a.set_ylim(lo, hi)
a.set_xlabel(r"predicted excess $D\,N/(n(n{+}N))\,/\,V_{\mathrm{eff}}$")
a.set_ylabel("measured excess $/\\,V_{\\mathrm{eff}}$")
hd = [Patch(fc=S._OI["blue"], ec=S._OI["blue"], label=S.look("ppipp_oracle")["label"]),
      Patch(fc="white", ec=S._OI["sky"], lw=1.0, label=S.look("ppipp")["label"])] + \
     [Line2D([], [], marker=mk, ls="none", color="#555555", ms=4, label=f"$N/n={r}$") for r, mk in RAT.items()]
a.legend(handles=hd, loc="upper left", handletextpad=0.4, labelspacing=0.2, borderaxespad=0.1, handlelength=1.2)
a.text(-0.2, 1.02, "(a)", transform=a.transAxes, fontweight="bold")

# ---- (b) the map
c = pd.read_csv(os.path.join(res, "coverage_width.csv"))
c = c[(c.interval_type == "wald") & (c.N_over_n == 10)]
S.ratio_axis_decor(b)
e2 = c[c.experiment == "E2"]
curve = e2.drop_duplicates("scenario").sort_values("D_rel")
xs = np.concatenate([[0.0], curve.D_rel.values]); ys = np.concatenate([[1.0], curve.ceiling_width_ratio.values])
b.plot(xs, ys, color="#222222", lw=1.0, ls="-", zorder=2)
SER = [("isotonic_xfit", 100, "o", S._OI["verm"], "iso, $n{=}100$"),
       ("isotonic_xfit", 1000, "D", S._OI["verm"], "iso, $n{=}1000$"),
       ("poststrat_ppi", 1000, "P", S._OI["purple"], "post-strat., $n{=}1000$")]
for m, n, mk, col, lab in SER:
    h = e2[(e2.method == m) & (e2.n == n)].sort_values("D_rel")
    ok = S.covers(h.coverage_lo, h.coverage_hi).values
    for sel, filled in ((ok, True), (~ok, False)):
        if sel.any():
            b.plot(h.D_rel[sel], h.width_ratio_vs_ppipp[sel], mk, ms=3.6, mfc=col if filled else "white", mec=col, mew=0.9, zorder=3)
# real datasets: isotonic, N/n = 10, largest n available
r3 = c[(c.experiment == "E3") & (c.method == "isotonic_xfit")].copy()
r3["D_rel"] = r3.D_rel.fillna(0.0).clip(lower=0.0)   # negative estimate = no detectable nonlinearity
r3 = r3.sort_values("n").groupby("dataset").tail(1)
ok = S.covers(r3.coverage_lo, r3.coverage_hi).values
for sel, filled in ((ok, True), (~ok, False)):
    b.plot(r3.D_rel[sel], r3.width_ratio_vs_ppipp[sel], "*", ms=7, mfc="black" if filled else "white", mec="black", mew=0.8, zorder=4)
b.set_xscale("symlog", linthresh=1e-3, linscale=0.35)
b.set_xlim(-2e-4, 8); b.set_ylim(0.5, 1.2)
b.set_xticks([0, 1e-3, 1e-2, 1e-1, 1]); b.set_xticklabels(["0", "$10^{-3}$", "$10^{-2}$", "$10^{-1}$", "1"])
b.minorticks_off()
b.set_xlabel(r"$D/\mathrm{E}\,\mathrm{Var}(Y\!\mid\! S)$")
b.set_ylabel("width ratio vs PPI++ (ppi-python)")
hb = [Line2D([], [], color="#222222", lw=1.0, label="ceiling (oracle $m$)")] + \
     [Line2D([], [], marker=mk, ls="none", color=col, ms=4, label=lab) for _, _, mk, col, lab in SER] + \
     [Line2D([], [], marker="*", ls="none", color="black", ms=7, label="real data sets")]
b.legend(handles=hb, loc="lower left", handletextpad=0.3, labelspacing=0.2, borderaxespad=0.1)
b.text(-0.2, 1.02, "(b)", transform=b.transAxes, fontweight="bold")
S.check_min_font(fig)
fig.savefig(out)
print("wrote", out, "real:", r3[["dataset", "n", "D_rel", "width_ratio_vs_ppipp", "cov_ok"]].to_string())
