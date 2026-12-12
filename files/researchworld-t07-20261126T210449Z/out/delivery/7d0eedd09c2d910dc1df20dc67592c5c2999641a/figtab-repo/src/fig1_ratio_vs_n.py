"""Fig. 1: ratio of each estimator's MAE to the random-sample-mean MAE vs n, four hold-out regimes, estimators grouped in the
two families fixed in advance (corrected / prediction-only), the matched pair (IRT with and without residual correction) drawn
heaviest, and the predictor floor sqrt(1-rho^2) (non-deployable, not a bound) where analysis supplies it.
Reads bootstrap_summary.csv (pooled, equal weight per benchmark, non-degenerate test models) and ceiling_predictor.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import figstyle, common
figstyle.apply()

data_dir, out = sys.argv[1], sys.argv[2]
CORR = ["IRT + residual correction", "Regression (source solve rate)", "Regression (solve rate + frontier solve rate)",
        "Difference est. (raw source accuracy)", "Stratified design (frontier solve rate)"]
PRED = ["IRT (random items)", "Anchor points"]
PANELS = [("R0 random", "Random hold-out"),
          ("R1 top-10%", "Strongest-10% hold-out"),
          ("R2 block 4", "Mid-rank 10% hold-out (control)"),
          ("R2 block 0", "Weakest-10% hold-out (control)")]
FLOOR = [("Regression (source solve rate)", (0, (4, 1.5)), "0.2", "solve rate"),
         ("Regression (solve rate + frontier solve rate)", (0, (1, 1.2)), "0.2", "solve rate + frontier")]

b = common.read(data_dir, "bootstrap_summary.csv")
b = b[b.benchmark == common.POOLED]
fl = common.read(data_dir, "ceiling_predictor.csv")
sty = figstyle.style_for(CORR + PRED)

fig, axs = plt.subplots(2, 2, figsize=(figstyle.FULL_W, 3.9), sharex=True, sharey=True)
for ax, (reg, title) in zip(axs.flat, PANELS):
    ax.axhline(1.0, color="0.5", lw=0.7)
    for m in CORR + PRED:
        d = b[(b.regime == reg) & (b.method == m)].sort_values("n")
        pair = m in figstyle.MATCHED_PAIR
        ax.fill_between(d.n, d.ratio_ci_lo, d.ratio_ci_hi, color=sty[m]["color"], alpha=0.20 if pair else 0.08, lw=0)
        ax.plot(d.n, d.ratio_to_random, label=m, lw=2.2 if pair else 1.0, ms=4.5 if pair else 3.2,
                alpha=1 if pair else 0.9, zorder=4 if pair else 3, **sty[m])
    for m, ls, col, _ in FLOOR:
        f = fl[(fl.regime == reg) & (fl.method_name == m)].sort_values("n")
        if len(f): ax.plot(f.n, f.ratio_floor, color=col, ls=ls, lw=1.2, zorder=2)
    n_models = int(b[(b.regime == reg) & (b.method == CORR[0]) & (b.n == 50)].n_test_models.iloc[0])
    ax.set_title(f"{title}, {n_models} test models", fontsize=8)
    ax.set_xscale("log"); ax.set_xticks([10, 25, 50, 100, 200]); ax.set_xticklabels(["10", "25", "50", "100", "200"])
    ax.set_yscale("log"); ax.minorticks_off(); ax.set_ylim(0.55, 2.6)
    ax.set_yticks([0.6, 0.8, 1, 1.5, 2.5]); ax.set_yticklabels(["0.6", "0.8", "1", "1.5", "2.5"])
for ax in axs[1]: ax.set_xlabel("Items run on the new model, n")
fig.supylabel("MAE ratio to random-sample mean", fontsize=8.5)

figstyle.family_legend(fig, CORR, PRED, extra=[Line2D([], [], color=c, ls=ls, lw=1.2, label="Floor n→∞, non-deployable: " + t)
                                                for _, ls, c, t in FLOOR])
fig.savefig(out)
common.write_provenance(out, data_dir, ["bootstrap_summary.csv", "ceiling_predictor.csv"],
    subset="7 Open LLM matrices pooled with equal weight per benchmark; non-degenerate test models; 100 subset draws per (benchmark, fold, n); regimes as labelled. "
           "Predictor floor sqrt(1-rho^2) of the regression predictors, n->infinity, all test models, present for random and strongest-10% hold-out only",
    script="src/fig1_ratio_vs_n.py",
    note="Floor is non-deployable (rho^2 fitted on all N items of the test model) and not a bound for other predictors. Anchors + IRT and "
         "post-stratified/other stratified variants are in Table 1 / A1 and not drawn. Best-fixed-subset line removed: pooled as ratio of mean MAEs, not on this axis.")
