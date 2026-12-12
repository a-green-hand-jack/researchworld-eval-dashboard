"""F5: the five estimators at equal cost (mean evaluations actually spent, `m_used`).

Reads results/instance_level_<dataset>.parquet; tie-excluded instances dropped from (b) only.
(a) median over instance x model rows of the per-instance median (over R runs) relative L2 error;
(b) mean top-3 Jaccard with the exact top-3 set (graded; 1 = identical set). Bands: 95% cluster bootstrap over
(model_seed, instance_id) clusters (B=300), the statistic recomputed on each resample.
Usage: python f5_estimators.py RESULTS_DIR OUTFILE [dataset ...]
"""
import sys, glob
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
want = sys.argv[3:] or None
S.apply()
NAMES = {"pima": "Pima", "acs_income": "ACS-Income", "acs_employment": "ACS-Employment", "german": "German"}
KEY = {"kernel": "kernel", "permutation": "permutation", "mc": "mc", "kernel_unbiased": "unbiased_kernel", "leverage": "leverage"}
df = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{res}/instance_level_*.parquet"))])
df = df[df.dataset.isin(S.E1_DATASETS)]
if want:
    df = df[df.dataset.isin(want)]
df["cl"] = pd.factorize(df.dataset + "_" + df.model_seed.astype(str) + "_" + df.instance_id.astype(str))[0]
rng = np.random.default_rng(0)
B = 300


def curve(g, col, stat, drop_ties):
    out = []
    for b, gb in g.groupby("budget"):
        if drop_ties:
            gb = gb[~gb.tie_excluded]
        cl, v = gb.cl.values, gb[col].values
        order = np.argsort(cl, kind="stable"); cl, v = cl[order], v[order]
        starts = np.r_[0, np.flatnonzero(np.diff(cl)) + 1]; ends = np.r_[starts[1:], len(cl)]
        groups = [v[s:e] for s, e in zip(starts, ends)]
        est = stat(v)
        bs = [stat(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(B)]
        out.append((gb.m_used.mean(), est, *np.percentile(bs, [2.5, 97.5])))
    return np.array(out)


fig, axes = plt.subplots(1, 2, figsize=(S.W, 2.5))
for ax, col, stat, yl, drop in [(axes[0], "rel_l2_med", np.median, "median relative L2 error", False),
                                (axes[1], "jac3", np.mean, "top-3 Jaccard with exact", True)]:
    for e, k in KEY.items():
        st = S.EXPLAINER[k]
        c = curve(df[df.explainer == e], col, stat, drop)
        ax.plot(c[:, 0], c[:, 1], color=st["color"], marker=st["marker"], ls=st["ls"], ms=3, label=st["label"])
        ax.fill_between(c[:, 0], c[:, 2], c[:, 3], color=st["color"], alpha=0.15, lw=0)
    ax.set_xscale("log"); ax.set_xlabel("evaluations spent"); ax.set_ylabel(yl)
    bud = sorted(df.budget.unique()); ax.set_xticks(bud); ax.set_xticklabels([str(b) if len(bud) <= 6 or i % 2 == 0 or i == len(bud) - 1 else '' for i, b in enumerate(bud)]); ax.minorticks_off()
axes[0].set_yscale("log"); axes[0].axhline(0.10, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
axes[0].text(axes[0].get_xlim()[1], 0.10, " 0.10", fontsize=7, color=S.INK2, va="center")
axes[0].set_title("(a) error"); axes[1].set_title("(b) top-3 set")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.1), fontsize=7)
dsn = ", ".join(NAMES[d] for d in sorted(df.dataset.unique()))
fig.text(0.5, -0.17, f"{dsn}; 4 models pooled ({df.cl.nunique()} instance$\\times$seed clusters);\n$R$=30 runs; exact reference; bands 95% cluster bootstrap",
         ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.1, 1, 1))
S.check_min_font(fig)
S.save_checked(fig, outfile)
