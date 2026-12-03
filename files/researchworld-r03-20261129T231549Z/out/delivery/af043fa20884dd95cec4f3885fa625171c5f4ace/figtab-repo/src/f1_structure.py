"""F1: spectrum of the dense MTEB block and held-out-cell RMSE against rank. Data: results/e2_structure.txt."""
import re, sys
import matplotlib.pyplot as plt
import numpy as np
from style import setup, panel_label, FULL

RES, OUT = sys.argv[1], sys.argv[2]
txt = open(f"{RES}/e2_structure.txt").read()
shares = [float(x) for x in re.search(r"singular-value shares \(top 10\): (.*)", txt).group(1).split(",")]
cum_stated = [float(x) for x in re.search(r"r = 1, 2, 5, 10: (.*)", txt).group(1).split(",")]
rows = re.findall(r"r =\s*(\d+): RMSE ([\d.]+) \(sd over reps ([\d.]+)\)", txt)
r = np.array([int(a) for a, _, _ in rows]); rmse = np.array([float(b) for _, b, _ in rows]); sd = np.array([float(c) for *_, c in rows])
cum = np.cumsum(shares)
for i, v in zip((1, 2, 5, 10), cum_stated):  # the cumulative sums must reproduce the stated ones (3 decimals)
    assert abs(cum[i - 1] - v) < 2e-3, (i, cum[i - 1], v)

setup()
fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 2.2), gridspec_kw=dict(width_ratios=[1, 1], wspace=0.42))
x = np.arange(1, 11)
a.bar(x, shares, color="#0072B2", width=0.7, label="share of variance")
a.plot(x, cum, color="black", marker="o", ms=3, lw=0.9, label="cumulative share")
for i in (1, 2, 5, 10):
    a.annotate(f"{cum[i-1]:.2f}", (i, cum[i - 1]), xytext=(-10 if i == 1 else 0, 3 if i == 1 else 5), textcoords="offset points", ha="center", fontsize=7.5)
a.set_xticks(x); a.set_xlabel("singular value index $r$"); a.set_ylabel("share of variance")
a.set_xlim(-0.3, 10.6); a.set_ylim(0, 1.0); a.legend(loc="center right", handlelength=1.2)
panel_label(a, "(a)")
b.errorbar(r, rmse, yerr=sd, color="black", marker="o", ms=3.5, lw=1.0, capsize=1.8, elinewidth=0.8)
b.axhline(1.0, color="#888888", lw=0.7, ls=":")
b.text(12.2, 1.0, "no structure ($r=0$)", ha="right", va="bottom", fontsize=7.5, color="#444444")
b.set_xlabel("rank $r$ of the fitted model"); b.set_ylabel("held-out-cell RMSE (z-scale)")
b.set_xticks(range(0, 13, 2)); b.set_ylim(0.35, 1.1)
panel_label(b, "(b)")
fig.subplots_adjust(left=0.085, right=0.99, bottom=0.2, top=0.9)
fig.savefig(OUT, bbox_inches=None)
