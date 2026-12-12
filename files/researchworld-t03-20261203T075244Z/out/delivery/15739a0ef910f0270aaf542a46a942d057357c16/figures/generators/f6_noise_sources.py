"""F6: how much the attribution vector moves between replicates under each source of randomness.

Reads results/noise_sources.csv (E2 background, E3 retraining; model seed 0, first 50 instances, 95% bootstrap CI over
instances as published there). Rows = sources, columns = (a) relative spread, (b) top-3 agreement; one panel row per dataset;
colour/marker = model. Coalition sampling is shown for KernelSHAP (PermutationSHAP is within 0.02 relative spread in the file).
Usage: python f6_noise_sources.py RESULTS_DIR OUTFILE
"""
import sys
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
n = pd.read_csv(f"{res}/noise_sources.csv")
NAMES = {"pima": "Pima", "acs_income": "ACS-Income"}
ROWS = [  # (label, source, detail)
    ("coalition, $m$=50", "coalition", "b100_kernel_m50"),
    ("coalition, $m$=200", "coalition", "b100_kernel_m200"),
    ("background, $b$=100", "background", "b100"),
    ("background, $b$=30", "background", "b30"),
    ("background, $b$=10", "background", "b10"),
    ("coalition + background", "both", "b100_kernel_m200"),
    ("retrain, seed only", "retrain_seed", "K=10"),
    ("retrain, bootstrap", "retrain_boot", "K=10"),
]
ds = [d for d in NAMES if d in set(n.dataset)]
models = ["lr", "rf", "xgb", "mlp"]
DS = {"pima": dict(color=S.BLUE, marker="o", label="Pima ($d$=8)"), "acs_income": dict(color=S.ORANGE, marker="s", label="ACS-Income ($d$=10)")}
fig, axes = plt.subplots(1, 2, figsize=(S.W - 0.1, 2.9), sharey=True)
off = np.linspace(-0.17, 0.17, len(ds))
for j, (col, xl) in enumerate([("rel_spread", "relative spread of $\\hat\\phi$"), ("top3_agree", "top-3 agreement between replicates")]):
    ax = axes[j]
    for k, d in enumerate(ds):
        st = DS[d]
        for r, (lab, src, det) in enumerate(ROWS):
            q = n[(n.dataset == d) & n.model.isin(models) & (n.source == src) & (n.detail == det)][f"{col}_mean"]
            if q.empty:
                continue
            y = r + off[k]  # mean over the model types, bar = min-max over model types
            ax.errorbar(q.mean(), y, xerr=[[q.mean() - q.min()], [q.max() - q.mean()]], fmt=st["marker"], color=st["color"],
                        ms=3.2, lw=0.9, capsize=0, label=st["label"] if r == 0 else None)
    ax.set_ylim(len(ROWS) - 0.4, -0.6)
    ax.set_yticks(range(len(ROWS)))
    ax.set_yticklabels([r[0] for r in ROWS])
    ax.grid(axis="y", visible=False)
    for y in (1.5, 4.5, 5.5):
        ax.axhline(y, color=S.GRID, lw=0.5)
    if col == "rel_spread":
        ax.set_xscale("log"); ax.set_xlim(0.01, 1)
    else:
        ax.set_xlim(0, 1.04); ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_title(f"({'ab'[j]}) " + ("relative spread" if j == 0 else "top-3 agreement"), fontsize=8)
    ax.set_xlabel(xl)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.01), fontsize=7.5)
fig.text(0.5, -0.07, "dot: mean over 4 model types, bar: min--max; model seed 0, 50 instances; coalition = KernelSHAP;\n$b$ = background size; retrain, seed only: RF, XGB, MLP (LR is deterministic)",
         ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.09, 1, 1))
S.check_min_font(fig)
S.save_checked(fig, outfile)
