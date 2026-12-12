"""Fig. 1: the corner-extrapolation picture. Everything plotted is an exact binomial
computation (no simulation, no fitted data): under Bernoulli(p) assignment a unit with
d neighbours has treated-neighbour fraction g ~ Binomial(d, p)/d.

Usage: python3 fig1_corner.py [outdir]   (default: this directory). Deterministic.
"""
import sys, os
import numpy as np
from scipy.stats import binom
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style

style.apply()
P = 0.5
DEGS = [(10, style.OKABE["blue"], "-", "o"), (30, style.OKABE["orange"], "--", "s"),
        (100, style.OKABE["green"], ":", "^")]
out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

fig, (a, b) = plt.subplots(1, 2, figsize=(style.FULL, 2.0),
                           gridspec_kw={"width_ratios": [1.35, 1], "wspace": 0.38})

# (a) density of the exposure fraction g; the estimator predicts at g=0 and g=1
for d, c, ls, m in DEGS:
    k = np.arange(d + 1)
    # pmf as a density on g: pmf * d
    dens = binom.pmf(k, d, P) * d
    a.plot(k / d, dens, color=c, ls=ls, label=f"$d={d}$")
a.axvline(0, color=style.OKABE["grey"], lw=0.7)
a.axvline(1, color=style.OKABE["grey"], lw=0.7)
a.set_xlim(-0.04, 1.04)
a.set_ylim(0, 9.5)
a.set_xlabel("treated-neighbour fraction $g$")
a.set_ylabel("density of $g$ under Bernoulli(0.5)")
a.text(0.02, 9.2, "all-control\ncorner", ha="left", va="top", fontsize=7)
a.text(0.98, 9.2, "all-treated\ncorner", ha="right", va="top", fontsize=7)
a.legend(loc="center left", bbox_to_anchor=(0.0, 0.55))
a.set_title("(a)", fontsize=8, loc="left")

# (b) corner distance Z1 = (1-p)/sd(g), sd(g) = sqrt(p(1-p)/d); grows as sqrt(d)
ds = np.logspace(0.4, 2.4, 100)
for p, c, ls in [(0.5, style.OKABE["blue"], "-"), (0.3, style.OKABE["red"], "--"),
                 (0.1, style.OKABE["green"], ":")]:
    b.plot(ds, (1 - p) / np.sqrt(p * (1 - p) / ds), color=c, ls=ls, label=f"$p={p}$")
b.set_xscale("log"); b.set_yscale("log")
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
b.set_xticks([3, 10, 30, 100, 250]); b.set_xticklabels(["3", "10", "30", "100", "250"])
b.yaxis.set_major_locator(FixedLocator([2, 5, 10, 20, 40]))
b.yaxis.set_major_formatter(FixedFormatter(["2", "5", "10", "20", "40"]))
b.yaxis.set_minor_locator(NullLocator())
b.set_xlabel("degree $d$")
b.set_ylabel("corner distance $Z$")
b.legend(loc="upper left")
b.set_title("(b)", fontsize=8, loc="left")

fig.savefig(os.path.join(out, "fig1_corner.pdf"))
