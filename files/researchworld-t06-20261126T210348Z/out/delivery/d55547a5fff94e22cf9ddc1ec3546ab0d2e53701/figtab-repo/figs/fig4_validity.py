"""Fig 4 (claims C0, C6): how far to trust a found attack and a first-order estimate.

usage: python3 fig4_validity.py RESULTS_TABLES_DIR OUT.pdf
Left (reads validity_exact_summary.csv): share of tiny instances where each search strategy's attack
size equals the exhaustive minimum; solid marker = deletion, open = flip; instances where the exhaustive
search did not finish are not in the share. Synthetic Bradley-Terry data is grey and labelled.
Right (reads validity_amip_summary.csv): median (and 10-90%) of refit shift / first-order predicted
shift for the same deleted votes, against the deleted share of the data.
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

ap = argparse.ArgumentParser()
ap.add_argument("tables"); ap.add_argument("out")
args = ap.parse_args()
V = style.VENUE
style.apply(V["text_width_in"], V["min_font_pt"])
ex = pd.read_csv(f"{args.tables}/validity_exact_summary.csv")
am = pd.read_csv(f"{args.tables}/validity_amip_summary.csv")
print(style.provenance(args.tables, ["validity_exact_summary.csv", "validity_amip_summary.csv"]))

SYN = ("synthetic BT (simulated)", "0.45", "*")
look = dict(style.DATASETS); look["synthetic"] = SYN
strat = [("frac_exact_g1", "greedy"), ("frac_exact_n1", "one-step\nNewton"), ("frac_exact_swap", "swap"),
         ("frac_exact_fw", "Frank-\nWolfe"), ("frac_exact", "best of\nall")]

fig, axs = plt.subplots(1, 2, figsize=(V["text_width_in"], 2.6), gridspec_kw=dict(width_ratios=[1.1, 1]))
ax = axs[0]
srcs = [k for k in look if k in set(ex.source)]
for i, key in enumerate(srcs):
    name, colr, mk = look[key]
    off = (i - (len(srcs) - 1) / 2) * 0.1
    for bud, filled in (("delete", True), ("flip", False)):
        r = ex[(ex.source == key) & (ex.budget == bud)]
        if r.empty:
            continue
        r = r.iloc[0]
        ax.plot(np.arange(len(strat)) + off, [r[c] for c, _ in strat], mk, ms=5, color=colr,
                mfc=colr if filled else "none", mew=0.7, ls="none")
ax.set_xticks(range(len(strat))); ax.set_xticklabels([n for _, n in strat])
ax.set_ylabel("share equal to the exact minimum"); ax.set_ylim(0.4, 1.02); ax.grid(True, axis="y")
ax.set_title("(a) search vs exhaustive minimum")

ax = axs[1]
for key, g in am.groupby("dataset"):
    name, colr, mk = look[key]
    ax.fill_between(g.frac_of_N, g.q10, g.q90, color=colr, alpha=0.2, lw=0)
    ax.plot(g.frac_of_N, g.median_ratio_refit_over_pred, "-", marker=mk, ms=4, color=colr)
ax.axhline(1, color="k", lw=0.7, ls="--")
ax.set_xscale("log"); ax.set_xticks([1e-3, 3e-3, 1e-2, 3e-2]); ax.set_xticklabels(["0.1%", "0.3%", "1%", "3%"])
ax.set_xlabel("share of the votes deleted"); ax.set_ylabel("refit shift / first-order shift")
ax.grid(True, which="major"); ax.set_title("(b) first-order estimate vs refit")

h = [Line2D([], [], marker=look[k][2], color=look[k][1], ls="none", ms=5) for k in srcs]
l = [look[k][0] for k in srcs]
h += [Line2D([], [], marker="o", color="k", ls="none", ms=4), Line2D([], [], marker="o", mfc="none", mec="k", ls="none", ms=4)]
l += ["solid: deletion", "open: flip"]
fig.legend(h, l, loc="upper center", ncol=4, fontsize=V["min_font_pt"], handletextpad=0.3,
           columnspacing=1.0, bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.80))
style.check_fonts(fig, V["min_font_pt"])
fig.savefig(args.out)
print("wrote", args.out, f"{style.check_width(args.out, V['text_width_in']):.2f} in wide")
