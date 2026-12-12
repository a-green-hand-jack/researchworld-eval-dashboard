"""F2: fraction of instances whose single run passes both pre-set criteria vs budget.

Reads results/cells_<dataset>.csv of experiment-repo (frac_pass with 95% cluster-bootstrap CI).
Rows: datasets found; columns: models; lines: explainers. x = mean evaluations actually spent.
Usage: python f2_reliability_vs_budget.py RESULTS_DIR OUTFILE
"""
import sys, glob, os
import pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
NAMES = {"pima": "Pima (d=8)", "acs_income": "ACS-Income (d=10)", "acs_employment": "ACS-Employment (d=16)", "german": "German (d=20)"}
ORDER = ["pima", "acs_income", "acs_employment", "german"]
MODELS = [("lr", "LR"), ("rf", "RF"), ("xgb", "XGBoost"), ("mlp", "MLP")]
EXPL = {"kernel": "kernel", "permutation": "permutation", "mc": "mc", "kernel_unbiased": "unbiased_kernel", "leverage": "leverage"}
dfs = {os.path.basename(p)[6:-4]: pd.read_csv(p) for p in glob.glob(f"{res}/cells_*.csv")}
dss = [d for d in ORDER if d in dfs]
allb = pd.concat(dfs.values()).budget.tolist()
R_RUNS = 30  # results/README.md: R = 30 independent runs per (instance, explainer, budget)
fig, axes = plt.subplots(len(dss), 4, figsize=(S.W, 1.55 * len(dss) + 0.75), sharex=True, sharey=True, squeeze=False)
for i, ds in enumerate(dss):
    df = dfs[ds]
    for j, (m, mname) in enumerate(MODELS):
        ax = axes[i, j]
        for e, key in EXPL.items():
            g = df[(df.model == m) & (df.explainer == e)].sort_values("budget")
            if g.empty:
                continue
            st = S.EXPLAINER[key]
            ax.plot(g.mean_evals, g.frac_pass, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3, label=st["label"])
            ax.fill_between(g.mean_evals, g.frac_pass_lo, g.frac_pass_hi, color=st["color"], alpha=0.15, lw=0)
        ax.axhline(0.95, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
        ax.axhline(0.80, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
        ax.set_xscale("log"); ax.set_ylim(-0.03, 1.03)
        tk = [t for t in (20, 50, 100, 200, 500, 1000, 2000, 5000) if t in set(allb)][::2 if len(set(allb)) > 5 else 1]
        ax.set_xticks(tk); ax.set_xticklabels([str(t) for t in tk])
        ax.minorticks_off()
        if i == 0:
            ax.set_title(mname)
        if j == 0:
            ax.set_ylabel(f"{NAMES[ds]}\nfraction passing" if len(dss) > 1 else "fraction passing")
        if i == len(dss) - 1:
            ax.set_xlabel("evaluations $m$")
        if i == 0 and j == 3:
            ax.text(1.04, 0.95, "95%", transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=7, color=S.INK2)
            ax.text(1.04, 0.80, "80%", transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=7, color=S.INK2)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.03), fontsize=7.5)
units = {d: int(dfs[d].n_units.max()) for d in dss}
note = "; ".join(f"{NAMES[d].split(' (')[0]}: {units[d]} instance$\\times$seed units" for d in dss)
import textwrap
txt = "\n".join(textwrap.wrap(f"{note}; $R$={R_RUNS} runs each; exact reference; bands: 95% cluster bootstrap", 85))
fig.text(0.5, -0.045, txt, ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.06 + 0.012 * txt.count("\n"), 1, 1))
S.check_min_font(fig)
S.save_checked(fig, outfile)
