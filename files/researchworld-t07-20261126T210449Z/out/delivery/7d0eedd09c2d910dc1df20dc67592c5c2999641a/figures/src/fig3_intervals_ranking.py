"""Fig. 3: (a) empirical coverage of nominal 95% intervals by estimator and regime; (b) pairwise ordering accuracy within the
strongest-10% group by true-score gap, with the closed form for the random mean. Reads coverage.csv and pairwise_by_gap.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import figstyle, common
figstyle.apply()

data_dir, out = sys.argv[1], sys.argv[2]
N_PAIR = 100
cov = common.read(data_dir, "coverage.csv")
pw = common.read(data_dir, "pairwise_by_gap.csv")
# grey, not colour: colours of this figure's panel (b) and of Figs. 1-2 mean estimators
REG = [("R0 random", "Random", "o", "0.0"), ("R1 top-10%", "Strongest 10%", "^", "0.0"),
       ("R2 block 0", "Weakest 10%", "s", "0.55")]
METH = ["Random sample mean", "IRT + residual correction", "Difference est. (raw source accuracy)",
        "Regression (source solve rate)", "Stratified design (solve rate)", "Post-stratified (solve rate)",
        "IRT (random items)", "Anchor points"]
N_CORR = 5  # rows 1..5 of METH are corrected, 6.. prediction-only
sty = figstyle.style_for(figstyle.ORDER)
from matplotlib.lines import Line2D

fig, (a, b) = plt.subplots(1, 2, figsize=(figstyle.FULL_W, 2.9), gridspec_kw=dict(width_ratios=[1.15, 1]))
ys = np.arange(len(METH))[::-1]
for k, (reg, lab, mk, col) in enumerate(REG):
    c = cov[(cov.regime == reg) & (cov.n == N_PAIR) & (cov.models_subset == "non-degenerate")].set_index("method_name")
    off = (1 - k) * 0.2
    t = c.loc[METH]
    a.errorbar(t.cov95, ys + off, xerr=[t.cov95 - t.cov95_lo, t.cov95_hi - t.cov95], fmt=mk, color=col, ms=3.5, elinewidth=0.7,
               capsize=1.2, mfc="none" if k == 0 else col, label=lab)
a.axvline(0.95, color="0.4", ls="--", lw=0.8)
for y in (ys[0] - 0.5, ys[N_CORR] - 0.5): a.axhline(y, color="0.8", lw=0.6)
a.set_yticks(ys); a.set_yticklabels([m.replace(" (raw source accuracy)", "").replace(" (source solve rate)", " (solve rate)")
                                    .replace(" (solve rate)", " (solve rate)") for m in METH], fontsize=figstyle.MIN_PT)
a.set_xlim(0.6, 1.02); a.set_xlabel(f"Coverage of nominal 95% intervals, n={N_PAIR}")
a.set_title("(a) Interval coverage", fontsize=8)
a.legend(loc="center left", bbox_to_anchor=(0.01, 0.6), fontsize=figstyle.MIN_PT, frameon=False, title="Hold-out", title_fontsize=figstyle.MIN_PT)

GAPS = list(pw.gap_bin.unique())
xs = np.arange(len(GAPS))
cf = pw[(pw.n == N_PAIR) & (pw.method_name == "Random sample mean")].set_index("gap_bin").loc[GAPS]
b.fill_between(xs, cf.cf_lo, cf.cf_hi, color="0.8", lw=0)
b.plot(xs, cf.closed_form, color="0.3", lw=1.2, ls="-")
PCORR = ["IRT + residual correction", "Regression (solve rate + frontier solve rate)", "Stratified design (frontier solve rate)"]
PPRED = ["IRT (random items)", "Anchor points"]
PM = ["Random sample mean"] + PCORR + PPRED
for m in PM:
    t = pw[(pw.n == N_PAIR) & (pw.method_name == m)].set_index("gap_bin").loc[GAPS]
    pair = m in figstyle.MATCHED_PAIR
    b.errorbar(xs + (PM.index(m) - 2.5) * 0.05, t.accuracy, yerr=[t.accuracy - t.acc_lo, t.acc_hi - t.accuracy], capsize=1.2,
               elinewidth=0.6, lw=2.0 if pair else 1.0, ms=4.2 if pair else 3.2, **sty[m])
b.axhline(0.5, color="0.5", lw=0.7)
b.set_xticks(xs); b.set_xticklabels([g.replace("[", "").replace(")", "").replace(", 100.0", "+").replace(", ", "–").replace(".0", "") for g in GAPS])
b.set_xlabel("True score gap of the pair (points)"); b.set_ylabel("Pairs ordered correctly")
b.set_title(f"(b) Strongest-10% pairs, n={N_PAIR}", fontsize=8); b.set_ylim(0.4, 1.0)
figstyle.family_legend(fig, PCORR, PPRED, extra=[
    Line2D([], [], color="0.3", lw=1.2, label="Random mean: closed form"),
    Line2D([], [], label="Random sample mean (empirical)", lw=1.0, ms=4, **sty["Random sample mean"])])
fig.savefig(out)
common.write_provenance(out, data_dir, ["coverage.csv", "pairwise_by_gap.csv"],
    subset="(a) non-degenerate test models, n=100, pooled with equal weight per benchmark; (b) pairs of test models inside the strongest-10% group of each benchmark, n=100, all test models",
    script="src/fig3_intervals_ranking.py")
