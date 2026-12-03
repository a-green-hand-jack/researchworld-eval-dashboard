"""F5: MAE against the target's accuracy gap to the sources (target accuracy minus the median source
accuracy of its partition), family-blocked interpolation (left) and extrapolation (right), per group.

Needs `by_distance.csv` rows with level == 'group' (as delivered, with their bootstrap interval) at S = all, k = 50.
Bins with fewer than MIN_T targets are drawn as hollow markers. The oracle is a skyline (target's own answers), not a competitor.
"""
import matplotlib.pyplot as plt
import numpy as np
import style
from common import *

METHODS = ["SRS", "SRS_CAL_ISO", "TINY_GP", "SADE", "ORACLE_IRT_D1"]
STYLE = {"SRS": ("#000000", "-", "o"), "SRS_CAL_ISO": ("#009E73", "-", "s"), "TINY_GP": ("#CC79A7", "-", "^"),
         "SADE": ("#D55E00", "-", "D"), "ORACLE_IRT_D1": ("#555555", ":", "x")}
SHORT = {"openllm_main": "Open-LLM main", "helm": "HELM", "low_signal": "Low-signal"}


def bin_label(lo, hi):
    """Bin of (target accuracy - median source accuracy), in percentage points; the end bins are open."""
    f = lambda v: f"{100 * v:g}".replace("-", "\u2212")
    if lo <= -1:
        return f"<{f(hi)}"
    if hi >= 1:
        return f">{f(lo)}"
    return f"{f(lo)}\nto {f(hi)}"


def main():
    p = parser(__doc__)
    p.add_argument("--low", action="store_true", help="the low-signal group alone (appendix file)")
    a = p.parse_args()
    style.apply()
    d = load(a.results, "by_distance", a.pilot)
    if "level" not in d:
        raise SystemExit("by_distance.csv has no group rows (level column): requested in experiment-repo#2")
    d = cell(d[d["level"] == "group"], S="all", k=50)
    groups = [g for g in GROUPS if g in set(d["group"]) and (g == "low_signal") == a.low]
    size = d.groupby("group")["n_benchmarks"].max()
    bins = sorted(set(zip(d["bin_lo"], d["bin_hi"])))   # one bin axis for every panel
    # main file: rows = interpolation/extrapolation, columns = groups; the low-signal file: one row, columns = splits
    one_row = len(groups) == 1
    fig, axes = plt.subplots(1 if one_row else 2, 2 if one_row else len(groups),
                             figsize=(style.TEXT_WIDTH, 2.4 if one_row else 3.3), sharey="row", sharex=True, squeeze=False)
    for i, g in enumerate(groups):
        for j, sp in enumerate(["interp", "extrap"]):
            ax = axes[0, j] if one_row else axes[j, i]
            dd = cell(d, group=g, split=sp)
            for m in METHODS:
                c, ls, mk = STYLE[m]
                r = dd[dd["method"] == m].sort_values("bin_lo")
                x = [bins.index((lo, hi)) for lo, hi in zip(r["bin_lo"], r["bin_hi"])]
                ax.fill_between(x, 100 * r["MAE_lo"], 100 * r["MAE_hi"], color=c, alpha=0.12, lw=0)
                ax.plot(x, 100 * r["MAE"], ls, color=c, lw=1.2, label=LABEL[m])
                thin = (r["n_benchmarks"] < size[g]).values   # a benchmark with < 3 targets in the bin drops out
                ax.plot(np.array(x)[~thin], 100 * r["MAE"].values[~thin], mk, color=c, ms=3.5)
                ax.plot(np.array(x)[thin], 100 * r["MAE"].values[thin], mk, mfc="white", color=c, ms=3.5, mew=0.8)
            ax.set_xticks(range(len(bins)), [bin_label(lo, hi) for lo, hi in bins], fontsize=style.ANNOT)
            ax.set_xlim(-0.4, len(bins) - 0.6)
            if one_row:
                ax.set_title(f"{SHORT[g]}, {'interpolation' if sp == 'interp' else 'extrapolation'}", loc="left",
                             fontsize=style.LABEL)
            elif j == 0:
                ax.set_title(SHORT[g], loc="left", fontsize=style.LABEL)
    if one_row:
        axes[0, 0].set_ylabel("MAE (pp)")
    else:
        for j, sp in enumerate(["Interpolation", "Extrapolation"]):
            axes[j, 0].set_ylabel(f"{sp}\nMAE (pp)")
    h, l = axes[0, 0].get_legend_handles_labels()
    if not one_row:
        for ax in axes[0]:
            ax.tick_params(labelbottom=True)
    fig.legend(h, l, loc="outside upper center", ncol=5, frameon=False, handlelength=1.4, columnspacing=0.8,
               handletextpad=0.3)
    fig.supxlabel("Target accuracy $-$ median source accuracy (pp, bin)", fontsize=style.LABEL)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
