"""Fig. 2: why the gain survives or not. (a) signed bias and (b) MAE ratio vs margin of the test score over the best source score,
corrected vs prediction-only estimators; (c) realised MAE ratio vs the n->infinity floor sqrt(1-rho^2) with the n-item prediction.
The source-only diagnostic (K2) is the appendix figure figA1_diagnostic.py.
Reads mechanism_margin_bins, rho2_by_cell, account_summary."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import figstyle, common
figstyle.apply()

data_dir, out = sys.argv[1], sys.argv[2]
CORR = ["IRT + residual correction", "Regression (source solve rate)", "Difference est. (raw source accuracy)"]
PRED = ["IRT (random items)", "Anchor points"]
M = CORR + PRED
sty = figstyle.style_for(M)
mc = common.read(data_dir, "margin_curve.csv")
rc = common.read(data_dir, "rho2_by_cell.csv")
ac = common.read(data_dir, "account_summary.csv")

fig = plt.figure(figsize=(figstyle.FULL_W, 3.5))
gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1])
a = fig.add_subplot(gs[0, 0]); b = fig.add_subplot(gs[1, 0], sharex=a); c = fig.add_subplot(gs[:, 1])

# (a) signed bias, (b) ratio, by margin: all regimes and controls pooled (R0, R1, R2 blocks, R3, thin_top, thin_rand), n=100, non-degenerate
mb = common.read(data_dir, "mechanism_margin_bins.csv")
mb = mb[mb.regime.str.startswith("All regimes") & (mb.models_subset == "non-degenerate") & (mb.n == 100)]
bins = ["(-inf, 0.0]", "(0.0, 2.0]", "(2.0, 5.0]", "(5.0, 10.0]", "(10.0, 20.0]", "(20.0, inf]"]
xs = np.arange(len(bins))
tick = ["≤0", "0–2", "2–5", "5–10", "10–20", ">20"]
one = mb[mb.method_name == M[0]].set_index("margin_bin_pts").loc[bins]
tick = [f"{t} ({int(c)})" for t, c in zip(tick, one.n_test_cells)]
for k, m in enumerate(M):
    t = mb[mb.method_name == m].set_index("margin_bin_pts").loc[bins]
    off = (k - 2) * 0.08
    pair = m in figstyle.MATCHED_PAIR
    kw = dict(capsize=1.5, elinewidth=0.6, lw=2.0 if pair else 1.0, ms=4.2 if pair else 3.2, **sty[m])
    a.errorbar(xs + off, t.signed_bias_pts, yerr=[t.signed_bias_pts - t.bias_lo, t.bias_hi - t.signed_bias_pts], **kw)
    b.errorbar(xs + off, t.ratio, yerr=[t.ratio - t.ratio_lo, t.ratio_hi - t.ratio], **kw)
nb = one.n_benchmarks.astype(int).tolist()
tick = [t + ("†" if k_ < 7 else "") for t, k_ in zip(tick, nb)]   # † = fewer than 7 benchmarks have cells in the bin
off_scale = mb[(mb.margin_bin_pts == bins[-1]) & mb.method_name.isin(PRED)].set_index("method_name").ratio
b.text(5.45, 4.0, "↑ off scale\n" + "\n".join(f"{m.split(' (')[0].replace('Anchor points','anchor')} {off_scale[m]:.1f}" for m in PRED),
       fontsize=figstyle.MIN_PT, ha="right", va="top", linespacing=1.1)
a.axhline(0, color="0.5", lw=0.7); b.axhline(1, color="0.5", lw=0.7)
b.set_xticks(xs); b.set_xticklabels(tick, rotation=40, ha="right"); plt.setp(a.get_xticklabels(), visible=False)
b.set_xlabel("Test minus best source score, points (cells); † fewer than 7 benchmarks\nBars: organisation bootstrap only (not the nested interval of the verdicts)", fontsize=7.5, linespacing=1.15)
a.set_ylabel("Signed bias, points", fontsize=7.5)
b.set_ylabel("MAE ratio", fontsize=7.5); b.set_yscale("log"); b.set_ylim(0.6, 4.2)
b.set_yticks([0.7, 1, 2, 4]); b.set_yticklabels(["0.7", "1", "2", "4"]); b.minorticks_off()
a.set_title("(a) Signed bias, n=100", fontsize=8); b.set_title("(b) MAE ratio to the random mean, n=100", fontsize=8, pad=2)

# (c) realised ratio vs the n->inf floor sqrt(1-rho^2); the n-item prediction is the floor times sqrt(n/(n-p-1))
reg = "Regression (source solve rate)"
x = rc[(rc.method_name == reg) & rc.n.isin([50, 100]) & rc.regime.isin(["R0", "R1", "R2", "R3"])].copy()
# the released cells are split by `degenerate`; pool the two parts of a cell by number of test models (means over test models), as in v0.1
for q in ("rho2", "error_ratio_realised", "error_ratio_predicted"):
    x[q] = x[q] * x.n_test_models
key = ["benchmark", "regime", "fold_group", "n"]
x = x.groupby(key, as_index=False)[["rho2", "error_ratio_realised", "error_ratio_predicted", "n_test_models"]].sum()
for q in ("rho2", "error_ratio_realised", "error_ratio_predicted"):
    x[q] = x[q] / x.n_test_models
x["floor"] = np.sqrt(1 - x.rho2)
x["infl"] = (x.error_ratio_predicted / x.floor) ** 2
# regime groups by marker only (colours of this figure's panels (a,b) mean estimators)
RG = {"R0": ("Random", "o", "0.15"), "R1": ("Strongest k%", "^", "0.15"), "R2": ("Rank blocks", "D", "0.15"),
      "R3": ("Organisation", "s", "0.15")}
for g, (lab, mk, col) in RG.items():
    for n, fill in ((50, True), (100, False)):
        y = x[(x.regime == g) & (x.n == n)]
        c.scatter(y.floor, y.error_ratio_realised, s=10, marker=mk, edgecolor=col, facecolor=col if fill else "none", lw=0.6)
c.plot([0.4, 1.05], [0.4, 1.05], color="0.4", lw=0.8)
c.set_xlim(0.5, 1.02); c.set_ylim(0.4, 1.02)
c.set_xlabel("Floor √(1−ρ²), n→∞"); c.set_ylabel("Realised MAE ratio")
r2 = ac[(ac.method_name == reg) & (ac.group == "all")].iloc[0]
infl = x.groupby("n").infl.median()
c.text(1.015, 0.415, f"filled n=50, open n=100\nn-item prediction above floor\nby {100*(infl[50]**.5-1):.1f}% (n=50), {100*(infl[100]**.5-1):.1f}% (n=100)\n"
       f"median |log(pred./realised)|\n{r2.median_abs_log_err:.3f}", fontsize=figstyle.MIN_PT, va="bottom", ha="right")
h = [plt.Line2D([], [], ls="", marker=mk, mfc=col, mec=col, ms=3.5, label=lab) for lab, mk, col in RG.values()]
c.legend(handles=h, loc="upper left", bbox_to_anchor=(0.0, 1.0), fontsize=figstyle.MIN_PT, frameon=False, handletextpad=0.2, labelspacing=0.2,
         title="Diagonal: n→∞ floor", title_fontsize=figstyle.MIN_PT, alignment="left")
c.set_title("(c) Realised ratio vs floor", fontsize=8)

figstyle.family_legend(fig, CORR, PRED)
fig.savefig(out)
common.write_provenance(out, data_dir, ["mechanism_margin_bins.csv", "rho2_by_cell.csv", "account_summary.csv"],
    subset="(a,b) margin bins, n=100, non-degenerate test models, cells of all regimes and controls pooled (R0, R1 top-10%/5%/20%, R2 blocks, R3, thin_top, thin_rand), equal weight per benchmark with >=3 cells in the bin; (c) per (benchmark, fold group of R0-R3, n in {50,100}) means over all test models (degenerate included, pooled by number of models) of regression on source solve rate, "
           "floor = sqrt(1-rho2) of the cell; controls (thin_top, thin_rand) not drawn",
    script="src/fig2_account.py",
    note="(a,b): organisation-only bootstrap CIs; the benchmark composition changes between bins (bins with fewer than 7 benchmarks are marked) and bins above 10 points are mostly thin_top cells, where source count and margin change together; (c) pools all test models including degenerate ones (MANIFEST) and rho2 is fitted on all N items of the test model.")
