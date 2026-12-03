"""Appendix Fig. A5: REG-A when the observed graph has a fraction q of wrong edges (H4, pre-registration rev. 11).

p = 1/2, sigma = 1, gamma = 1, 500 replications per cell. Rows: exposure features from range 1 (neighbours) and range 1+2 (neighbours and
two-hop); columns: d = 10 and d = 40. Filled markers: Erdos-Renyi, hollow markers: random-regular, n = 2000. RMSE is the file's un-normalised RMSE;
bars are 1.96 MC SE. Input: results/rev11/h4_cells.csv. Usage: python3 figA5_h4_wrong_edges.py
"""
import argparse
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA5_h4_wrong_edges.pdf")
ap.add_argument("--h4", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
h = pd.read_csv(a.h4 or common.RESULTS + "/rev11/h4_cells.csv", dtype={"range": str})
# marker and colour of each mechanism as in Fig. 3
MECH = [("linear", O["black"], "o"), ("interaction", O["grey"], "s"), ("saturating", O["blue"], "^"),
        ("sigmoid", O["red"], "v"), ("two_hop", O["green"], "D"), ("equilibrium", O["purple"], "P")]
fig, axes = plt.subplots(2, 2, figsize=(style.FULL, 4.0), sharex=True, gridspec_kw={"hspace": 0.34, "wspace": 0.22})
for i, rg in enumerate(["1", "1+2"]):
    for j, d in enumerate([10, 40]):
        ax = axes[i, j]
        for name, col, mk in MECH:
            for g, filled, dx in [("er", True, -0.004), ("rr", False, 0.004)]:
                t = h[(h["range"] == rg) & (h.graph == f"{g}_d{d}_n2000") & (h.mech == name)].sort_values("q")
                ax.errorbar(t.q + dx, t.rmse, yerr=1.96 * t.rmse_mcse, color=col, marker=mk, ms=3.8, lw=0.7,
                            mfc=col if filled else "white", mec=col, mew=0.8, elinewidth=0.6, capsize=0, label=name if filled else None)
        ax.set_title(f"({'abcd'[2 * i + j]}) range {rg}, $d$ = {d}", loc="left", fontsize=8)
        ax.set_ylim(0, 2.45 if rg == "1+2" else 1.45)
        if j == 0: ax.set_ylabel("RMSE of REG-A")
        if i == 1: ax.set_xlabel("fraction $q$ of wrong edges")
        ax.set_xticks([0, 0.05, 0.1, 0.2, 0.4]); ax.set_xticklabels(["0", ".05", ".1", ".2", ".4"])
h_, l_ = axes[0, 0].get_legend_handles_labels()
from matplotlib.lines import Line2D
h_ += [Line2D([], [], ls="none", marker="o", ms=3.8, mfc=c, mec=c, color=c) for c in ["0.3"]] + [Line2D([], [], ls="none", marker="o", ms=3.8, mfc="white", mec="0.3")]
l_ += ["ER (filled)", "random-regular (hollow)"]
fig.legend(h_, l_, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=4, fontsize=7, handlelength=1.4, columnspacing=0.8, handletextpad=0.3)
style.save(fig, a.out)
