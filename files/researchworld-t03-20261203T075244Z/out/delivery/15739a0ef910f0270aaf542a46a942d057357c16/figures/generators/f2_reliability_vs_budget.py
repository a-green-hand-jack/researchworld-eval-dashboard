"""F2 (main text, compact): fraction of instances whose single run passes both pre-set criteria vs evaluations.

Reads results/cells_<dataset>.csv. One panel per dataset; one line per explainer = median over the model types of the
per-model pass fraction at each budget, band = min-max over model types. The Arrhythmia panel (E5, d=279) has XGBoost only,
so there the line is that model's pass fraction and the band its 95% cluster-bootstrap interval.
x = mean evaluations actually spent (averaged over models).  The 4-model x dataset layout is f2_app_models.py.
Usage: python f2_reliability_vs_budget.py RESULTS_DIR OUTFILE
"""
import sys, glob, os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
PANELS = [("pima", "Pima"), ("acs_income", "ACS-Inc."), ("acs_employment", "ACS-Emp."),
          ("german", "German"), ("arrhythmia", "Arrhythmia, XGB")]
EXPL = {"kernel": "kernel", "permutation": "permutation", "mc": "mc", "kernel_unbiased": "unbiased_kernel", "leverage": "leverage"}
dfs = {os.path.basename(p)[6:-4]: pd.read_csv(p) for p in glob.glob(f"{res}/cells_*.csv")}
panels = [(d, t) for d, t in PANELS if d in dfs]
fig, axes = plt.subplots(1, len(panels), figsize=(S.W - 0.1, 2.3), sharey=True, squeeze=False)
axes = axes[0]
for ax, (ds, title) in zip(axes, panels):
    df = dfs[ds]
    single = ds == "arrhythmia"
    if single:
        df = df[df.model == "xgb"]
    for e, key in EXPL.items():
        g = df[df.explainer == e]
        st = S.EXPLAINER[key]
        if single:
            a = g.sort_values("budget"); x, y, lo, hi = a.mean_evals, a.frac_pass, a.frac_pass_lo, a.frac_pass_hi
        else:
            a = g.groupby("budget").agg(x=("mean_evals", "mean"), y=("frac_pass", "median"), lo=("frac_pass", "min"), hi=("frac_pass", "max"))
            x, y, lo, hi = a.x, a.y, a.lo, a.hi
        ax.plot(x, y, color=st["color"], marker=st["marker"], ls=st["ls"], ms=2.5, lw=1.1, label=st["label"])
        ax.fill_between(x, lo, hi, color=st["color"], alpha=0.15, lw=0)
    for y in (0.95, 0.80):
        ax.axhline(y, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
    ax.set_xscale("log"); ax.set_ylim(-0.03, 1.03); ax.minorticks_off()
    bs = sorted(df.budget.unique())
    gm = (bs[0] * bs[-1]) ** 0.5  # middle tick: the budget nearest the geometric mean of the ends
    tk = [bs[0], min(bs[1:-1], key=lambda b: abs(np.log(b / gm))), bs[-1]]
    if single:
        tk = [500, 5000]
    ax.set_xticks(tk); ax.set_xticklabels([f"{t:,}".replace(",", "") for t in tk])
    n = int(df.n_units.max())
    ax.set_title(f"{title}\n$d$={int(df.d.iloc[0])}, $n$={n}", fontsize=7.5)
    ax.set_xlabel("evaluations $m$")
axes[0].set_ylabel("fraction passing")
axes[-1].text(1.04, 0.95, "95%", transform=axes[-1].get_yaxis_transform(), ha="left", va="center", fontsize=7, color=S.INK2)
axes[-1].text(1.04, 0.80, "80%", transform=axes[-1].get_yaxis_transform(), ha="left", va="center", fontsize=7, color=S.INK2)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.01), fontsize=7, handlelength=1.6, columnspacing=0.9, handletextpad=0.4)
fig.tight_layout(rect=(0, 0.1, 1, 1), w_pad=0.4)
S.check_min_font(fig)
S.save_checked(fig, outfile)
