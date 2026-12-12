"""F4: probability that a single run's top-3 set differs from the exact one, vs the exact 3rd/4th gap.

Reads results/instance_level_<dataset>.parquet. Rows with a tie at rank 3 (valid3 False / tie_excluded) are dropped.
Left: raw gap g = (|phi|_(3)-|phi|_(4))/||phi||. Right: gap in units of the run-to-run noise, g / sd_rel
(sd_rel = total sd of the runs' attribution vector / ||mean attribution||). Each point = a quantile bin of
instance x model x budget rows (equal counts), mean of 1 - p_top3_exact; bars = 95% cluster bootstrap over
(model_seed, instance_id) clusters, B=500.
Usage: python f4_flip_vs_gap.py RESULTS_DIR OUTFILE [dataset ...]
"""
import sys, glob, os
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
want = sys.argv[3:] or None
S.apply()
NAMES = {"pima": "Pima", "acs_income": "ACS-Income", "acs_employment": "ACS-Employment", "german": "German"}
df = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{res}/instance_level_*.parquet"))])
df = df[df.dataset.isin(S.E1_DATASETS)]
if want:
    df = df[df.dataset.isin(want)]
df = df[df.valid3 & ~df.tie_excluded & (df.sd_rel > 0)].copy()
df["flip"] = 1 - df.p_top3_exact
df["z"] = df.gap3 / df.sd_rel
df["cl"] = df.dataset + "_" + df.model_seed.astype(str) + "_" + df.instance_id.astype(str)
rng = np.random.default_rng(0)
B, NB = 500, 10
HERE = {k: S.EXPLAINER[k] for k in ("kernel", "permutation", "mc", "leverage")}
KEYMAP = {"kernel": "kernel", "permutation": "permutation", "mc": "mc", "leverage": "leverage"}


def binned(g, xcol):
    g = g.copy()
    g["bin"] = pd.qcut(g[xcol].rank(method="first"), NB, labels=False)
    cl = pd.factorize(g.cl)[0]; ncl = cl.max() + 1
    num = np.zeros((NB, ncl)); den = np.zeros((NB, ncl))
    np.add.at(num, (g.bin.values, cl), g.flip.values); np.add.at(den, (g.bin.values, cl), 1)
    x = g.groupby("bin")[xcol].median().values
    est = num.sum(1) / den.sum(1)
    w = rng.multinomial(ncl, np.ones(ncl) / ncl, size=B).T  # ncl x B
    bs = (num @ w) / np.maximum(den @ w, 1)
    return x, est, np.percentile(bs, 2.5, axis=1), np.percentile(bs, 97.5, axis=1)


fig, axes = plt.subplots(1, 2, figsize=(S.W - 0.1, 2.05), sharey=True)
for ax, xcol, xl in zip(axes, ["gap3", "z"], ["raw gap $g$ (fraction of $\\|\\phi\\|$)", "gap in noise units, $g/\\mathrm{sd}$"]):
    for e, st in HERE.items():
        g = df[df.explainer == e]
        x, y, lo, hi = binned(g, xcol)
        ax.plot(x, y, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3, label=st["label"])
        ax.fill_between(x, lo, hi, color=st["color"], alpha=0.15, lw=0)
    ax.set_xscale("log"); ax.set_xlabel(xl)
axes[0].set_ylabel("P(top-3 $\\neq$ exact)")
axes[0].set_title("(a) raw gap"); axes[1].set_title("(b) gap / run-to-run noise")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.045), columnspacing=1.2, handlelength=1.6, fontsize=7)
nrows = df[df.explainer == "kernel"].cl.nunique()
dsn = ", ".join(NAMES[d] for d in sorted(df.dataset.unique()))
fig.text(0.5, -0.095, f"{dsn}; all budgets, models;\n{nrows} instance$\\times$seed clusters; 10 equal-count bins; bands 95% cluster bootstrap",
         ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.04, 1, 1), pad=0.4)
S.check_min_font(fig)
S.save_checked(fig, outfile)
