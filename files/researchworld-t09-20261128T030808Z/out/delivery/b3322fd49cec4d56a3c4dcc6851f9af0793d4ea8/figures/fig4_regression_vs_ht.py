"""Fig. 4 (claim: where regression beats design-based estimators in d, and what DM misses).

Degree suite, random-regular graphs (n = 2000, d = 5..80), p = 1/2, sigma = 1, Bernoulli design.
Top row: RMSE of DM, REG-A, REG-O and the design-based estimators, log-y, one panel per mechanism
(one curved, one linear). HT and Hajek enter at the declared rule's q (ht_rule_q: the largest grid q with at least
20 expected exposed units per arm) and 'oracle' is the lowest RMSE over both families and over all grid q whose
estimate is defined in at least 90% of replications (chosen with hindsight; favourable to HT). Bars are 1.96 MC SE.
Bottom row: share of replications in which the HT estimate is undefined (1 - n_valid / n_rep) at strict exposure
q = 1, at q = 0.9 and at the declared q.
Input: results/cells.csv. Usage: python3 fig4_regression_vs_ht.py [--mechs sigmoid linear] [--out fig4_regression_vs_ht.pdf]
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--mechs", nargs=2, default=["sigmoid", "linear"])
ap.add_argument("--p", type=float, default=0.5)
ap.add_argument("--sigma", type=float, default=1.0)
ap.add_argument("--min-valid", type=float, default=0.9)
ap.add_argument("--out", default="fig4_regression_vs_ht.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
df = common.select(c, suite="degree", p=a.p, sigma=a.sigma, n=2000)
df = df[df.graph.str.startswith("rr_")].copy()
df["q"] = df.method.str.extract(r"-q([0-9.]+)$")[0].astype(float)
df["und"] = 1 - df.n_valid / df.n_rep
df["family"] = np.where(df.method.str.startswith("HT-"), "HT", np.where(df.method.str.startswith("HAJ-"), "HAJ", ""))
ds = sorted(df.d_mean.unique())

fig, axes = plt.subplots(2, 2, figsize=(style.FULL, 3.2), sharex=True, gridspec_kw={"height_ratios": [3, 1.15], "hspace": 0.12, "wspace": 0.08})
SERIES = [  # label, colour, line, marker, mfc
    ("DM", O["grey"], (0, (1, 1)), "x", None),
    ("REG-A", O["blue"], "-", "o", O["blue"]),
    ("REG-O", O["sky"], "--", "s", O["sky"]),
    ("HT, declared $q$", O["red"], "-.", "^", O["red"]),
    ("Hájek, declared $q$", O["orange"], "-.", "v", O["orange"]),
    ("HT/Hájek, oracle $q$", O["black"], (0, (5, 1)), "D", "white"),
]


def series(sub, label):
    if label == "DM":
        s = sub[sub.method == "DM"]
    elif label in ("REG-A", "REG-O"):
        s = sub[sub.method == label]
    elif label.startswith("HT,"):
        s = sub[(sub.family == "HT") & np.isclose(sub.q, sub.ht_rule_q)]
    elif label.startswith("Hájek"):
        s = sub[(sub.family == "HAJ") & np.isclose(sub.q, sub.ht_rule_q)]
    else:
        s = sub[(sub.family != "") & (sub.und <= 1 - a.min_valid)]
        s = s.loc[s.groupby("d_mean").rmse.idxmin()]
    return s.sort_values("d_mean")


for j, (mech, tag) in enumerate(zip(a.mechs, "ab")):
    ax, bx = axes[0, j], axes[1, j]
    sub = df[df.mech == mech]
    for i, (label, col, ls, mk, mfc) in enumerate(SERIES):
        s = series(sub, label)
        ax.errorbar(s.d_mean * 1.045 ** (i - 2.5), s.rmse, yerr=1.96 * s.rmse_mcse, color=col, ls=ls, marker=mk, ms=3.6, lw=1.2,
                    capsize=1.2, elinewidth=0.6, mfc=mfc if mfc else col, label=label)
    ax.set_yscale("log"); ax.set_xscale("log")
    ax.set_title(f"({tag}) {mech.replace('_', ' ')} response", loc="left", fontsize=8)
    for k, (lab, ls, mk, qq) in enumerate([("strict $q{=}1$", "-", "o", 1.0), ("$q{=}0.9$", "--", "s", 0.9), ("declared $q$", ":", "^", None)]):
        h = sub[(sub.family == "HT") & (np.isclose(sub.q, qq) if qq else np.isclose(sub.q, sub.ht_rule_q))].sort_values("d_mean")
        bx.plot(h.d_mean, h.und, ls=ls, marker=mk, ms=3.2, color=[O["red"], O["orange"], O["black"]][k], lw=1.2, label=lab)
    bx.set_ylim(-0.08, 1.12); bx.set_yticks([0, 0.5, 1]); bx.set_yticklabels(["0", ".5", "1"])
    bx.set_xlabel("degree $d$")
    XT = [int(d) for d in ds]
    bx.xaxis.set_major_locator(FixedLocator(XT)); bx.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT]))
    bx.xaxis.set_minor_locator(NullLocator())
axes[0, 0].set_ylabel("RMSE of $\\hat\\tau$")
axes[1, 0].set_ylabel("HT undefined")
axes[1, 1].tick_params(labelleft=False); axes[0, 1].tick_params(labelleft=False)
axes[0, 0].sharey(axes[0, 1])
axes[0, 0].set_ylim(0.06, 2.2)
axes[0, 0].yaxis.set_major_locator(FixedLocator([0.1, 0.2, 0.5, 1, 2])); axes[0, 0].yaxis.set_major_formatter(FixedFormatter(["0.1", "0.2", "0.5", "1", "2"]))
axes[0, 0].yaxis.set_minor_locator(NullLocator())
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=3, fontsize=7, handlelength=2.2, labelspacing=0.2, columnspacing=1.0)
axes[1, 1].legend(loc="center right", fontsize=7, handlelength=1.8, labelspacing=0.1, borderaxespad=0.1)
style.save(fig, a.out)
