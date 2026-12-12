"""Fig 5 (claim C5): paired ratio k_human / k_gpt4 per model pair, MT-Bench human vs GPT-4 on the same cells.

usage: python3 fig5_paired.py RESULTS_TABLES_DIR OUT.pdf
Reads e5_pairs.csv, e5_pooled.csv. One dot per model pair (sorted by ratio) with its question-bootstrap
interval; grey band = factor-2 band [1/2, 2]; solid line and shaded strip = pooled median ratio and its interval.
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import style

ap = argparse.ArgumentParser()
ap.add_argument("tables"); ap.add_argument("out")
args = ap.parse_args()
V = style.VENUE
style.apply(V["text_width_in"], V["min_font_pt"])
p = pd.read_csv(f"{args.tables}/e5_pairs.csv")
pool = pd.read_csv(f"{args.tables}/e5_pooled.csv").set_index("budget")
print(style.provenance(args.tables, ["e5_pairs.csv", "e5_pooled.csv"]))
name, colr, mk = style.DATASETS["mth"]

fig, axs = plt.subplots(1, 2, figsize=(V["text_width_in"], 2.4), sharey=True)
for ax, bud, title in zip(axs, ["delete", "flip"], ["delete $k$ votes", "flip $k$ votes"]):
    d = p[p.budget == bud].sort_values("ratio_k").reset_index(drop=True)
    ax.axhspan(0.5, 2, color="0.9", lw=0)
    ax.axhline(1, color="k", lw=0.6, ls=":")
    r = pool.loc[bud]
    ax.axhspan(r.pooled_ci_lo, r.pooled_ci_hi, color=colr, alpha=0.25, lw=0)
    ax.axhline(r.pooled_ratio_median_over_pairs, color=colr, lw=1.2)
    ax.errorbar(d.index, d.ratio_k, yerr=[d.ratio_k - d.ratio_k_ci_lo, d.ratio_k_ci_hi - d.ratio_k],
                fmt=mk, ms=4, color=colr, ecolor=colr, elinewidth=0.6, capsize=0)
    ax.set_yscale("log"); ax.set_yticks([0.25, 0.5, 1, 2]); ax.set_yticklabels(["0.25", "0.5", "1", "2"])
    ax.minorticks_off()
    ax.set_xlabel(f"model pair (n={len(d)}), sorted"); ax.set_title(title)
    ax.set_xticks([])
    ax.text(0.02, 0.97, f"pooled {r.pooled_ratio_median_over_pairs:.2f} "
            f"[{r.pooled_ci_lo:.2f}, {r.pooled_ci_hi:.2f}]", transform=ax.transAxes, va="top",
            fontsize=V["min_font_pt"])
axs[0].set_ylabel(r"$k_{\mathrm{human}}/k_{\mathrm{GPT\text{-}4}}$")
fig.tight_layout()
style.check_fonts(fig, V["min_font_pt"])
fig.savefig(args.out)
print("wrote", args.out, f"{style.check_width(args.out, V['text_width_in']):.2f} in wide")
