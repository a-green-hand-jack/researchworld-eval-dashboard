"""F6 (appendix): bias and RMSE of the SADE variants against k: w=0 (imputation only), tuned w, w=1
(difference estimator) and SRS; family-blocked interpolation, S = all, per group.

Needs `bias_variance.csv` rows with level == 'group' (as delivered, with bootstrap intervals).
Bias is prediction minus truth, in percentage points.
"""
import matplotlib.pyplot as plt
import style
from common import *

VARIANTS = [("SRS", "SRS mean", "#000000", "o"), ("w=0", "$w{=}0$", "#0072B2", "s"),
            ("tuned", "tuned $w$ (SADE)", "#D55E00", "D"), ("w=1", "$w{=}1$", "#009E73", "^")]


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    d = load(a.results, "bias_variance", a.pilot)
    if "level" not in d:
        raise SystemExit("bias_variance.csv has no group rows (level column): requested in experiment-repo#2")
    d = cell(d[d["level"] == "group"], split="interp", S="all")
    groups = [g for g in GROUPS if g in set(d["group"])]
    fig, axes = plt.subplots(len(groups), 2, figsize=(style.TEXT_WIDTH, 2.3 * len(groups)), sharex=True, squeeze=False)
    for i, g in enumerate(groups):
        for j, (col, name) in enumerate([("bias", "Bias (pp)"), ("rmse", "RMSE (pp)")]):
            ax = axes[i, j]
            for v, lab, c, mk in VARIANTS:
                r = cell(d, group=g, variant=v).sort_values("k")
                ax.fill_between(r["k"], 100 * r[col + "_lo"], 100 * r[col + "_hi"], color=c, alpha=0.15, lw=0)
                ax.plot(r["k"], 100 * r[col], "-" + mk, color=c, ms=3, label=lab)
            if col == "bias":
                ax.axhline(0, color="black", lw=0.8)
            ax.set_xscale("log")
            ks = sorted(d["k"].unique())
            ax.set_xticks(ks, [str(k) for k in ks]); ax.minorticks_off()
            ax.set_ylabel(name)
            ax.set_title(GROUPS[g] if j == 0 else "", loc="left", fontsize=style.LABEL)
    fig.supxlabel("$k$ (items run on the target)", fontsize=style.LABEL)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=4, frameon=False, handletextpad=0.3, columnspacing=1.0)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
