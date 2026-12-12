"""Fig. A2 (appendix): source-count controls. Same estimators and axes as Fig. 1; (left) random hold-out with a random half of the other models as
sources, (right) strongest-10% hold-out with the weakest half of the other models as sources. Source count and margin change together in the right panel.
Reads bootstrap_summary.csv (pooled, equal weight per benchmark, non-degenerate test models) and mechanism_margin_distribution.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import figstyle, common
figstyle.apply()

data_dir, out = sys.argv[1], sys.argv[2]
CORR = ["IRT + residual correction", "Regression (source solve rate)", "Regression (solve rate + frontier solve rate)",
        "Difference est. (raw source accuracy)", "Stratified design (frontier solve rate)"]
PRED = ["IRT (random items)", "Anchor points"]
PANELS = [("Control: random hold-out, half sources", "R0 random", "Random hold-out, half the sources"),
          ("Control: top-10%, weakest-50% sources", "R1 top-10%", "Strongest-10% hold-out, weakest-half sources")]

b = common.read(data_dir, "bootstrap_summary.csv")
b = b[b.benchmark == common.POOLED]
md = common.read(data_dir, "mechanism_margin_distribution.csv")
md = md[md.models_subset == "non-degenerate"].set_index("regime")
sty = figstyle.style_for(CORR + PRED)

fig, axs = plt.subplots(1, 2, figsize=(figstyle.FULL_W, 2.9), sharex=True, sharey=True)
for ax, (reg, parent, title) in zip(axs, PANELS):
    ax.axhline(1.0, color="0.5", lw=0.7)
    for m in CORR + PRED:
        d = b[(b.regime == reg) & (b.method == m)].sort_values("n")
        pair = m in figstyle.MATCHED_PAIR
        ax.fill_between(d.n, d.ratio_ci_lo, d.ratio_ci_hi, color=sty[m]["color"], alpha=0.20 if pair else 0.08, lw=0)
        ax.plot(d.n, d.ratio_to_random, lw=2.2 if pair else 1.0, ms=4.5 if pair else 3.2,
                alpha=1 if pair else 0.9, zorder=4 if pair else 3, **sty[m])
    n_models = int(b[(b.regime == reg) & (b.method == CORR[0]) & (b.n == 50)].n_test_models.iloc[0])
    ax.set_title(f"{title}\n{n_models} test models; margin median {md.loc[reg].margin_median:.1f} (parent {md.loc[parent].margin_median:.1f}) points", fontsize=7)
    ax.set_xscale("log"); ax.set_xticks([10, 25, 50, 100, 200]); ax.set_xticklabels(["10", "25", "50", "100", "200"])
    ax.set_yscale("log"); ax.minorticks_off(); ax.set_ylim(0.55, 9)
    ax.set_yticks([0.6, 1, 2, 4, 8]); ax.set_yticklabels(["0.6", "1", "2", "4", "8"])
    ax.set_xlabel("Items run on the new model, n")
axs[0].set_ylabel("MAE ratio to random-sample mean", fontsize=8.5)

figstyle.family_legend(fig, CORR, PRED)
fig.savefig(out)
common.write_provenance(out, data_dir, ["bootstrap_summary.csv", "mechanism_margin_distribution.csv"],
    subset="7 Open LLM matrices pooled with equal weight per benchmark; non-degenerate test models; 100 subset draws per (benchmark, fold, n). Left: the random-hold-out test sets with a random half of the other models as sources "
           "(regime 'Control: random hold-out, half sources'); right: the strongest-10% test models with the weakest 50% of the other models as sources (regime 'Control: top-10%, weakest-50% sources'). Margin = true score minus best source score",
    script="src/figA2_source_controls.py",
    note="In the right panel source count and margin change together (median margin 18.8 vs 3.4 points in the parent regime), so it does not separate them; the left panel shows halving the sources in R0 is not detectable in the family means (family_contrasts.csv).")
