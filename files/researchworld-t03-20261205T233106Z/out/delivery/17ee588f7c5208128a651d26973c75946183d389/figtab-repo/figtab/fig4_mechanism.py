"""Fig 4: where single-run failures concentrate (claim C3).

Usage: python3 fig4_mechanism.py RESULTS_DIR OUTPUT.pdf
Inputs (experiment-repo `results/`): mechanism_bins.csv (failure rate by margin/SE bin, version oracle|observable),
mechanism_auroc.csv (AUROC of margin/SE vs confidence, d, model class), variance_attribution.csv (McFadden pseudo-R2).
(a) failure rate vs margin/SE with CI, oracle and observable apart; (b) AUROC with CI, scope = all budgets below the
library default; (c) variance attribution: pseudo-R2 of each factor alone and lost when dropped from the full model.
A panel whose file is absent or empty is left out; nothing is filled.
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import style

style.apply()
C = style.COLOR
res, out = sys.argv[1], sys.argv[2]


def read(name):
    p = os.path.join(res, name)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


bins, auc, va = read("mechanism_bins.csv"), read("mechanism_auroc.csv"), read("variance_attribution.csv")
nb = read("mechanism_after_budget.csv")   # nested models; the row "budget (log m/d)" is the budget-only comparator
VER_COLOR = {"oracle": C["lr"], "observable": C["rf"]}
VER_LABEL = {"oracle": "oracle ($\\phi^\\ast$)", "observable": "observable (split half)"}
fig = plt.figure(figsize=(style.TEXT_WIDTH_IN, 2.98))
gs = GridSpec(2, 2, figure=fig, width_ratios=[1.25, 1], hspace=0.95, wspace=0.8)

ax = fig.add_subplot(gs[:, 0])
for i, v in enumerate(v for v in VER_COLOR if v in set(bins.get("version", []))):
    g = bins[bins.version == v].sort_values("bin_lo")
    x = np.arange(len(g)) + (i - 0.5) * 0.12
    ax.errorbar(x, g.fail_rate, yerr=[g.fail_rate - g.ci_lo, g.ci_hi - g.fail_rate], color=VER_COLOR[v],
                marker="o" if v == "oracle" else "s", ms=3.5, lw=1.1, capsize=1.5, label=VER_LABEL[v])
    labels = [f"{lo:g}" for lo in g.bin_lo]
    ax.set_xticks(np.arange(len(g))); ax.set_xticklabels(labels)
ax.set_xlabel("margin/SE (lower edge of bin)"); ax.set_ylabel("share of pairs failing\nthe criterion")
ax.set_ylim(0, 1); ax.legend(frameon=False, loc="upper right", fontsize=style.MIN_PT, handlelength=1.5)
ax.set_title("(a)", loc="left", fontsize=style.MIN_PT, pad=3)

ax = fig.add_subplot(gs[0, 1])
if len(auc):
    a = auc[auc.scope == "all budgets below default"] if (auc.scope == "all budgets below default").any() else auc.iloc[:0]
    scores = [s_ for s_ in ["margin/SE", "budget m/d", "confidence |2p-1|", "d", "model class"] if s_ in set(auc.score)]
    lab = {"margin/SE": "margin/SE", "budget m/d": "budget $m/d$", "confidence |2p-1|": "confidence", "d": "$d$",
           "model class": "model class"}
    for i, (v, g) in enumerate(a.groupby("version")):
        key = "oracle" if v.startswith("oracle") else "observable"
        for j, s in enumerate(scores):
            r = g[g.score == s]
            if r.empty:
                continue
            y = j + (i - 0.5) * 0.28
            ax.errorbar(r.auroc, y, xerr=[r.auroc - r.ci_lo, r.ci_hi - r.auroc], color=VER_COLOR[key],
                        marker="o" if key == "oracle" else "s", ms=3.5, lw=1.1, capsize=1.5)
        w = auc[auc.scope == "all budgets below default [within cell x budget, mean over groups]"]
        w = w[w.version == v]   # within-group mean (no CI in the file); only defined for scores that vary within a group
        for j, s in enumerate(scores):
            r = w[w.score == s]
            if len(r):
                ax.plot(r.auroc, j + (i - 0.5) * 0.28, ls="none", marker="o" if key == "oracle" else "s", ms=3.5,
                        mfc="white", mec=VER_COLOR[key], mew=1.0)
    ax.plot([], [], ls="none", marker="o", ms=3.5, color="black", label="pooled (95% CI)")
    ax.plot([], [], ls="none", marker="o", ms=3.5, mfc="white", mec="black", label="within cell $\\times$ $B$")
    ax.legend(frameon=False, fontsize=style.MIN_PT, loc="lower right", handletextpad=0.2, borderaxespad=0.1)
    ax.axvline(0.5, color="black", lw=0.5)
    ax.set_yticks(range(len(scores))); ax.set_yticklabels([lab[s] for s in scores]); ax.invert_yaxis()
    ax.set_xlabel("AUROC for inadequate instance")
ax.set_title("(b)", loc="left", fontsize=style.MIN_PT, pad=3)

ax = fig.add_subplot(gs[1, 1])
if len(va):
    va = va.copy()
    va["factor"] = va.factor.replace({"budget B": "budget $\\log_2 B$"})
    b = nb[nb.model == "budget (log m/d)"] if len(nb) else nb
    if len(b):   # budget-only comparator: only its R2 alone exists (no drop-one value), so no black bar is drawn for it
        va = pd.concat([va, pd.DataFrame({"factor": ["budget $\\log(m/d)$"], "mcfadden_r2_alone": [b.mcfadden_r2.iloc[0]],
                                         "mcfadden_r2_drop_one": [np.nan]})], ignore_index=True)
    va = va.sort_values("mcfadden_r2_alone")
    y = np.arange(len(va))
    ax.barh(y + 0.18, va.mcfadden_r2_alone, height=0.34, color=C["grey"], label="alone")
    ax.barh(y - 0.18, va.mcfadden_r2_drop_one.fillna(0), height=0.34, color="black", label="lost if dropped")
    ax.set_yticks(y); ax.set_yticklabels(va.factor)
    ax.set_xlabel("McFadden pseudo-$R^2$"); ax.legend(frameon=False, fontsize=style.MIN_PT, loc="lower right", handlelength=1.2)
ax.set_title("(c)", loc="left", fontsize=style.MIN_PT, pad=3)
for a_ in fig.axes:
    for s in ("top", "right"):
        a_.spines[s].set_visible(False)
fig.subplots_adjust(left=0.12, right=0.985, top=0.95, bottom=0.135)
fig.savefig(out)
