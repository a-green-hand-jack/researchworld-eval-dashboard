"""F6 (claim C5): median cost-to-#1 and reachable share per rule under each cap family and margin eps.

Reads results/raw/{helm,ollb}_dedup_K20.csv.gz (cap families, raw points, k = m) and the sensitivity
verdicts results/verdict/*_eps{0,0.5,1}_lite.json (cap B, eps varied; `median_cost_by_rule`,
`infeasible_share_by_rule`). Cell = median over the contenders that can reach #1 (points); second line =
share of the 20 contenders that can.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm

import common
import style

CAPS = [("A", "A"), ("Bp", "B\u2032"), ("B", "B"), ("C", "C"), ("D", "D")]
EPS = ["0", "0.5", "1"]


def cells(b):
    """rule x column matrices of median cost and reachable share."""
    d = common.raw(b)
    kmax = d.k.max()
    d = d[(d.currency == "raw") & (d.k == kmax) & d.rule.isin(style.RULES)]
    cols, labs = [], []
    for cap, lab in CAPS:
        g = d[d.cap == cap]
        if g.empty:
            continue
        med = g.groupby("rule").points.median()  # NaN costs are skipped
        reach = g.groupby("rule").cost_obj.apply(lambda s: s.notna().mean())
        cols.append((med, reach)); labs.append(lab)
    cols.append(None); labs.append("")
    for e in EPS:
        v = json.load(open(common.RES / "verdict" / f"{b}_dedup_K20_eps{e}_lite.json"))
        import pandas as pd
        med = pd.Series(v["median_cost_by_rule"]); reach = 1 - pd.Series(v["infeasible_share_by_rule"])
        cols.append((med, reach)); labs.append(e)
    M = np.full((len(style.RULES), len(cols)), np.nan)
    R = np.full_like(M, np.nan)
    for j, c in enumerate(cols):
        if c is None:
            continue
        for i, r in enumerate(style.RULES):
            M[i, j] = c[0].get(r, np.nan); R[i, j] = c[1].get(r, np.nan)
    return M, R, labs


def main():
    style.apply()
    data = {b: cells(b) for b in ("helm", "ollb")}
    ncol = [data[b][0].shape[1] for b in data]
    fig, axs = plt.subplots(1, 2, figsize=(5.5, 3.3), gridspec_kw=dict(width_ratios=ncol, wspace=0.04))
    fig.subplots_adjust(left=0.135, right=0.995, top=0.84, bottom=0.03)
    norm = LogNorm(vmin=1, vmax=1500)
    cmap = plt.get_cmap("Blues")
    for k, (ax, (b, name)) in enumerate(zip(axs, [("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")])):
        M, R, labs = data[b]
        ax.imshow(np.where(np.isnan(M), np.nan, np.clip(M, 1, None)), cmap=cmap, norm=norm, aspect="auto")
        ax.grid(False)
        for i in range(M.shape[0]):
            for j in range(M.shape[1]):
                if np.isnan(R[i, j]):
                    continue
                if np.isnan(M[i, j]):
                    ax.text(j, i, "--\n0%", ha="center", va="center", fontsize=style.MIN_PT, color=style.MUTED, linespacing=0.95)
                    continue
                dark = norm(max(M[i, j], 1)) > 0.6
                m = M[i, j]
                t = f"{m:.0f}" if m >= 10 else f"{m:.1f}"
                ax.text(j, i, f"{t}\n{100 * R[i, j]:.0f}%", ha="center", va="center", fontsize=style.MIN_PT,
                        color="white" if dark else style.INK, linespacing=0.95)
        ax.set_xticks(range(len(labs)), labs)
        ax.xaxis.tick_top()
        ax.set_yticks(range(len(style.RULES)), [style.NAME[r] for r in style.RULES] if k == 0 else [])
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ncap = labs.index("")
        ax.annotate("cap family", (0.5 * (ncap - 1), -0.95), annotation_clip=False, ha="center", va="bottom", fontsize=style.MIN_PT + 1)
        ax.annotate("margin $\\epsilon$ (cap B)", (ncap + 1 + 0.5 * (len(EPS) - 1), -0.95), annotation_clip=False, ha="center", va="bottom", fontsize=style.MIN_PT + 1)
        ax.annotate(name, (0.5 * (len(labs) - 1), -1.75), annotation_clip=False, ha="center", va="bottom", fontsize=style.MIN_PT + 1, fontweight="bold")
    common.save(fig, "F6")
    plt.close(fig)


if __name__ == "__main__":
    main()
