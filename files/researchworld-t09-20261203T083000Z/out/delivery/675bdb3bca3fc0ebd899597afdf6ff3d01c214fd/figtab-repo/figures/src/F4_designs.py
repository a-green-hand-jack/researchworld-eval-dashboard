"""F4 (E4): ratio of relative RMSE, cluster randomization (Louvain res. 1, cluster prob. 0.5) / Bernoulli(0.5), same graph instances.
Interval: 95% percentile bootstrap over replicates within graph instance (the two designs use different assignments, so unpaired)."""
import numpy as np, matplotlib as mpl, matplotlib.ticker
from common import *

setup()
df = load("E4")
EST = ["dm", "reg_frac", "oracle"]
SHP = [("frac", "fraction"), ("sat", "saturating"), ("pow3", "cubic"), ("twohop", "two-hop")]
GR = [("sbm", 0.02, "SBM, mix 0.02"), ("sbm", 0.1, "SBM, mix 0.1"), ("sbm", 0.3, "SBM, mix 0.3"), ("ws", None, "WS"), ("rgg", None, "RGG"),
      ("er", None, "ER"), ("ba", None, "BA")]
B = 400
rng = np.random.default_rng(0)

def rel_err(d, e):
    return (d[e].astype(float) - d.tau) / d.tau.abs()

def rmse_boot(d, e):
    """point and bootstrap draws of the pooled relative RMSE; resample replicates within each graph instance."""
    groups = [rel_err(g, e).to_numpy() for _, g in d.groupby("graph_seed")]
    groups = [g[np.isfinite(g)] for g in groups]
    pt = np.sqrt(np.mean(np.concatenate(groups) ** 2))
    draws = np.empty(B)
    for b in range(B):
        draws[b] = np.sqrt(np.mean(np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups]) ** 2))
    return pt, draws

rows = []
for gk, mix, glab in GR:
    d = df[df.graph == gk]
    if mix is not None:
        d = d[np.isclose(d.g_mix.astype(float), mix)]
    for sh, _ in SHP:
        ds = d[(d.o_shape == sh)]
        for e in EST:
            a, ad = rmse_boot(ds[ds.design == "clus_0.5_1.0"], e)
            b0, bd = rmse_boot(ds[ds.design == "bern_0.5"], e)
            lr = np.log(ad / bd)
            rows.append(dict(graph=glab, outcome=sh, est=e, ratio=a / b0, lo=np.exp(np.percentile(lr, 2.5)), hi=np.exp(np.percentile(lr, 97.5))))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(HERE, "F4_designs_data.csv"), index=False)      # numbers behind the figure
fig, axes = plt.subplots(1, 4, figsize=(FULL, 2.7), sharey=True)
off = {"dm": -0.22, "reg_frac": 0, "oracle": 0.22}
for ax, (sh, shl) in zip(axes, SHP):
    for e in EST:
        r = R[(R.outcome == sh) & (R.est == e)].set_index("graph").loc[[g[2] for g in GR]]
        y = np.arange(len(GR)) + off[e]
        _, col, mk = STYLE[e]
        ax.errorbar(r.ratio, y, xerr=[r.ratio - r.lo, r.hi - r.ratio], fmt=mk, color=col, ms=3.5, lw=0.8, capsize=1, label=STYLE[e][0])
    ax.axvline(1, color="0.4", lw=0.8, ls="--")
    ax.set_xscale("log"); ax.set_xlim(0.1, 4); ax.set_xticks([0.1, 0.3, 1, 3]); ax.set_xticklabels(["0.1", "0.3", "1", "3"])
    ax.set_title(shl, fontsize=8); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
    ax.axhline(2.5 + 0.0, color="0.85", lw=0.5)
axes[0].set_yticks(range(len(GR))); axes[0].set_yticklabels([g[2] for g in GR]); axes[0].invert_yaxis()
fig.supxlabel("relative RMSE: cluster design / Bernoulli  (< 1: cluster randomization better)", fontsize=7.5, y=0.07)
h, l = axes[0].get_legend_handles_labels()
fig.tight_layout(w_pad=0.6, rect=(0, 0.1, 1, 1))
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=6.5, bbox_to_anchor=(0.5, -0.02))
save(fig, "F4_designs")
