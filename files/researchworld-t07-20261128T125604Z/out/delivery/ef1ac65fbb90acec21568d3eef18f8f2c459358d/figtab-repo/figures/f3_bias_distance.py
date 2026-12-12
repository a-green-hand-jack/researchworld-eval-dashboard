"""F3: where the gain of a source-fitted predictor changes sign. usage: f3_bias_distance.py RESULTS_DIR OUT.pdf
Per target at k = 50 (random, top, family, size splits pooled; targets with p in {0,1} dropped), from per_target.parquet:
(a) mean log MSE ratio to uniform against D_acc (distance of the target's accuracy above the sources' accuracy range; 0 = inside the range),
(b) mean signed bias (accuracy points) against D_acc, (c) mean log MSE ratio against D_nn (nearest-source Hamming distance), targets with D_acc = 0 only.
Targets are pooled directly (benchmarks weighted by their number of targets, unlike the random-effects pool of F2); band = 95% bootstrap over targets, heavy lines only.
D_acc and D_nn use the target's full row: analysis-only, not available to any method."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "common"))
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
K, NB, B = 50, 5, 300
style.apply()
sty = {**style.METHOD_STYLE, **style.MB_STYLE}
HEAVY = ["ney/ridge-diff", "cf5/ridge-xf", "ney/plain"]
LIGHT = ["pub/lasso", "pub/metalite", "pub/pirt", "pub/dopt", "srs/irt-mb"]
pt = pd.read_parquet(res / "per_target.parquet", columns=["group", "method", "k", "bias", "mse_srs", "log_ratio", "D_nn", "D_acc"])
pt = pt[(pt.k == K) & pt.group.isin(style.SPLITS) & pt.method.isin(HEAVY + LIGHT) & (pt.mse_srs > 0)].copy()
EDG = [-1, 0, 0.02, 0.05, 0.1, 1]
LAB = ["0", "≤.02", "≤.05", "≤.1", ">.1"]
pt["ab"] = pd.cut(pt.D_acc, EDG, labels=False)
rng = np.random.default_rng(0)


def curve(d, key, col, scale=1.0, ci=False):
    """mean of col per bin of key, optional bootstrap band; returns (bins, mean, lo, hi)."""
    bins = sorted(d[key].unique()); mu, lo, hi = [], [], []
    for b_ in bins:
        v = d.loc[d[key] == b_, col].to_numpy() * scale
        mu.append(v.mean())
        if ci:
            bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1); lo.append(np.percentile(bs, 2.5)); hi.append(np.percentile(bs, 97.5))
    return bins, np.array(mu), np.array(lo), np.array(hi)


# (c): D_acc = 0 targets, equal-count D_nn bins
c0 = pt[pt.D_acc == 0].copy()
ref = c0[c0.method == "ney/plain"]
ed = np.quantile(ref.D_nn, np.linspace(0, 1, NB + 1)); ed[0] -= 1e-9
c0["nb"] = pd.cut(c0.D_nn, ed, labels=False)
xc = c0[c0.method == "ney/plain"].groupby("nb").D_nn.median()
nA = pt[pt.method == "ney/plain"].groupby("ab").size()

fig, axes = plt.subplots(1, 3, figsize=(style.fig_width(1.0), 2.55), gridspec_kw=dict(width_ratios=[1.15, 1.15, 1], wspace=0.42))
aA, aB, aC = axes
for ax, (key, col, scale, dd, xs) in zip(axes, [("ab", "log_ratio", 1, pt, None), ("ab", "bias", 100, pt, None), ("nb", "log_ratio", 1, c0, xc)]):
    for m in LIGHT + HEAVY:
        d = dd[dd.method == m]; st = sty[m]; hv = m in HEAVY
        bins, mu, lo, hi = curve(d, key, col, scale, ci=hv)
        x = np.array(bins) if xs is None else xs.loc[bins].to_numpy()
        if col == "log_ratio": mu, lo, hi = np.exp(mu), np.exp(lo), np.exp(hi)
        if hv: ax.fill_between(x, lo, hi, color=st["color"], alpha=0.15, lw=0, zorder=2.5)
        ax.plot(x, mu, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.6 if hv else 2.6, lw=1.6 if hv else 0.8, alpha=1 if hv else 0.75, zorder=4 if hv else 2)
    ax.grid(True, axis="y")
    if key == "ab":     # Lasso on non-top targets only, bins with >= 15 such targets: is it the accuracy range or the top split?
        d = dd[(dd.method == "pub/lasso") & (dd.group != "top") & (dd.D_acc > 0)]
        bins, mu, _, _ = curve(d, key, col, scale)
        n_nt = d.groupby("ab").size()
        keep = [i for i, b_ in enumerate(bins) if n_nt[b_] >= 15]
        mu = np.exp(mu) if col == "log_ratio" else mu
        ax.plot(np.array(bins)[keep], mu[keep], ls="none", marker="o", mfc="white", mec=sty["pub/lasso"]["color"], ms=5, mew=1.0, zorder=5)
        NT = {int(b_): int(n_nt[b_]) for b_ in bins}
    if col == "log_ratio":
        ax.axhline(1, color="0.35", lw=0.8, zorder=1); ax.set_yscale("log"); ax.set_ylim(0.04, 25)
        ax.set_yticks([0.1, 0.25, 0.5, 1, 2, 5, 10]); ax.set_yticklabels(["0.1", "0.25", "0.5", "1", "2", "5", "10"]); ax.minorticks_off()
    else:
        ax.axhline(0, color="0.35", lw=0.8, zorder=1)
aA.set_xticks(range(5)); aA.set_xticklabels([f"{l}\n{nA.get(i, 0)}" for i, l in enumerate(LAB)]); aB.set_xticks(range(5)); aB.set_xticklabels(LAB)
aA.set_xlabel("D_acc above sources' range\n(targets per bin below)"); aB.set_xlabel("D_acc above sources' range")
aC.set_xlabel("D_nn (nearest source)"); aC.set_xticks([0.05, 0.15, 0.25]); aC.tick_params(labelleft=False)
aA.set_ylabel("MSE ratio to uniform"); aB.set_ylabel("signed bias (accuracy points)"); 
for ax, t in zip(axes, ["(a) MSE ratio, all targets", "(b) signed bias, all targets", "(c) inside the range"]): ax.set_title(t, loc="left", fontsize=style.MIN_PT + 0.5)
h = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=1.6, ms=3.6) for m in HEAVY]
l = ["P-a  Neyman + ridge diff.", "P-b  strict cross-fit ridge", "P-c  Neyman, no predictor"]
h2 = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=0.8, ms=2.6, alpha=0.75) for m in LIGHT]
h2.append(Line2D([], [], ls="none", marker="o", mfc="white", mec=sty["pub/lasso"]["color"], ms=5, mew=1.0))
l2 = [sty[m]["name"].replace(" (published)", "").replace(", own fit", "").replace(" (model only)", ", model only") for m in LIGHT] + ["Lasso, non-top-split targets only"]
kw = dict(frameon=False, handlelength=2.4, labelspacing=0.3, title_fontsize=style.MIN_PT)
fig.legend(h, l, loc="lower left", bbox_to_anchor=(0.0, 0.97), title="design-unbiased cells (band: 95% CI)", alignment="left", **kw)
fig.legend(h2, l2, loc="lower left", bbox_to_anchor=(0.40, 0.97), ncol=2, title="source-fitted predictors (no CI)", alignment="left", columnspacing=0.7, **{**kw, "handlelength": 2.0})
style.save(fig, out)
tp = pt[(pt.method == "ney/plain")]
print("non-top targets with D_acc>0 per bin (open circles drawn where >=15):", NT)
print("computed from", res.name, f"| k={K}; targets with D_acc>0 by split:", tp[tp.D_acc > 0].groupby("group").size().to_dict(), "| with D_acc=0:", tp[tp.D_acc == 0].groupby("group").size().to_dict(),
      "| panel (c) targets:", len(ref), "D_nn bin medians", xc.round(3).tolist())
