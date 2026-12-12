"""Fig 1: how many instances a single run is adequate for, against the budget, one panel per (dataset, model) cell (left);
and how the per-instance reliability spreads at the library-default budget, per dataset (right).

Reads experiment-repo results/setting_level.csv: estimand `vs_reference` (one run against the exact phi*),
instance_set `population`, one estimator, tau. Grid panels: `share_ge_tau`, the share of the 100 instances whose
per-instance reliability r_i is at least tau, with its 95% instance-bootstrap interval (`share_lo`/`share_hi`),
against `budget` (nominal model evaluations per run, log axis). The share is the quantity condition (ii) of the
verdict reads (adequate needs share >= 0.90, the horizontal line); the dashed vertical line is the library-default
budget (`is_default`). Right column (one panel per dataset, aligned with the grid rows): the empirical distribution
function of r_i at that default budget, pooled over the models of the dataset (4 x 100 population instances), one curve
per claim that has a per-instance reliability (top-1, top-3 set, top-3 order RBO, sign; results/instance_level.parquet,
columns r_<claim>, estimator code ks); the vertical line is tau, so the curve at tau is the share of instances below it.
Draws every cell present.
usage: fig1_budget_curves.py SETTING_LEVEL.csv INSTANCE_LEVEL.parquet OUT.pdf [--est kernel_paired] [--claims ...] [--tau 0.9]
"""
import argparse, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.ticker
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

ap = argparse.ArgumentParser()
ap.add_argument("setting"); ap.add_argument("instance"); ap.add_argument("out")
ap.add_argument("--est", default="kernel_paired"); ap.add_argument("--set", default="population")
ap.add_argument("--claims", default="top1,topk3,rbo,sign,rel_l2_le_0.10")
ap.add_argument("--tau", type=float, default=0.9)
a = ap.parse_args()
claims = a.claims.split(",")
code = fs.EST_CODE_OF[a.est]

v = pd.read_csv(a.setting)
v = v[(v.estimator == a.est) & (v.instance_set == a.set) & (v.estimand == "vs_reference")
      & (v.tau == a.tau) & v.claim.isin(claims) & v.share_ge_tau.notna()]
ds = [d for d in fs.DATASETS if d in set(v.dataset)]
ms = [m for m in fs.MODELS if m in set(v.model)]
inst = pd.read_parquet(a.instance)
inst = inst[(inst.estimator_code == code) & (inst.instance_set == a.set)]

fs.apply()
nr, nc = len(ds), len(ms)          # rows: datasets, columns: models
W = fs.VENUE["text_width_in"]
H = 3.3
ph, pw, gv, gh = 0.66, 0.67, 0.09, 0.06     # panel height/width and gaps (in)
x0, top_in = 0.70, 0.22
fig = plt.figure(figsize=(W, H))
fx, fy = (lambda inch: inch / W), (lambda inch: inch / H)
def rect(x, y, w, h): return [fx(x), 1 - fy(y + h), fx(w), fy(h)]   # x, y from top-left, inches
axs = np.empty((nr, nc), dtype=object)
for i, d in enumerate(ds):
    for j, m in enumerate(ms):
        ax = axs[i, j] = fig.add_axes(rect(x0 + j * (pw + gh), top_in + i * (ph + gv), pw, ph),
                                      sharex=axs[0, j] if i else None, sharey=axs[0, 0] if (i or j) else None)
        cell = v[(v.dataset == d) & (v.model == m)]
        for c in claims:
            r = cell[cell.claim == c].sort_values("budget")
            if r.empty: continue
            ax.plot(r.budget, r.share_ge_tau, color=fs.CLAIM_COLOR[c], ls=fs.CLAIM_STYLE[c],
                    marker=fs.CLAIM_MARKER[c], ms=2.0, lw=1.0, label=fs.CLAIM_LABEL[c])
            ax.fill_between(r.budget, r.share_lo, r.share_hi, color=fs.CLAIM_COLOR[c], alpha=0.15, lw=0)
        base = cell[cell.is_default].budget
        if len(base): ax.axvline(base.iloc[0], color="#555555", lw=0.8, ls=(0, (2, 2)))
        ax.axhline(a.tau, color="#222222", lw=0.6)
        ax.set_xscale("log"); ax.set_ylim(-0.04, 1.04); ax.set_yticks([0, 0.5, 1]); ax.set_yticklabels(["0", ".5", "1"])
        ax.set_xticks([1e2, 1e4]); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xlim(25, 6e4)
        if i == 0: ax.set_title(fs.MODEL_LABEL[m], pad=2)
        if j == 0: ax.set_ylabel(fs.DATASET_LABEL[d].replace(" (", "\n("), labelpad=2)
        else: ax.tick_params(labelleft=False)
        if i < nr - 1: ax.tick_params(labelbottom=False)
        else: ax.set_xticklabels(["$10^2$", "$10^4$"])
fig.text(fx(x0 + (nc * pw + (nc - 1) * gh) / 2), 1 - fy(top_in + nr * ph + (nr - 1) * gv + 0.36),
         "model evaluations per run (dashed line: library default)", ha="center", va="center")
# right: distribution of per-instance reliability at the default budget, pooled over the models of a dataset
dist = [c for c in claims if f"r_{c}" in inst.columns]
bud = {d: int(v[(v.dataset == d) & v.is_default].budget.iloc[0]) for d in ds}
xr = x0 + nc * pw + (nc - 1) * gh + 0.55
bx = []
for i, d in enumerate(ds):
    ax = fig.add_axes(rect(xr, top_in + i * (ph + gv), W - xr - 0.05, ph), sharex=bx[0] if bx else None, sharey=bx[0] if bx else None)
    bx.append(ax)
    for c in dist:
        x = np.sort(inst[(inst.dataset == d) & inst.model.isin(ms) & (inst.budget == bud[d])][f"r_{c}"].dropna().to_numpy())
        ax.step(np.r_[0, x, 1.0], np.r_[0, np.arange(1, len(x) + 1) / len(x), 1.0], where="post", color=fs.CLAIM_COLOR[c],
                ls=fs.CLAIM_STYLE[c], lw=1.1)
    ax.axvline(a.tau, color="#222222", lw=0.6)
    ax.set_yscale("log"); ax.set_xlim(0, 1.0); ax.set_ylim(0.0015, 1.0)
    ax.set_yticks([0.01, 0.1, 1]); ax.set_yticklabels([".01", ".1", "1"]); ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xticks([0, 0.5, 1.0]); ax.set_xticklabels(["0", ".5", "1"])
    if i == 0: ax.set_title("at the default budget", pad=2)
    if i < nr - 1: ax.tick_params(labelbottom=False)
    ax.text(0.03, 0.93, fs.DATASET_LABEL[d].split(" (")[0], transform=ax.transAxes, va="top", ha="left", fontsize=7)
fig.text(fx(xr + (W - xr) / 2 - 0.1), 1 - fy(top_in + nr * ph + (nr - 1) * gv + 0.36), "reliability $r_i$ of an instance", ha="center", va="center")
fig.text(fx(xr - 0.42), 1 - fy(top_in + (nr * ph + (nr - 1) * gv) / 2), "share of instances below", rotation=90, va="center", ha="center")
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=len(h), bbox_to_anchor=(0.5, 0.0), handlelength=2.0, columnspacing=1.0, handletextpad=0.4,
           fontsize=7)
fig.text(fx(0.02), 1 - fy(0.09), "(a)", fontweight="bold", va="center")
fig.text(fx(0.12), 1 - fy(top_in + (nr * ph + (nr - 1) * gv) / 2), "share of instances with $r_i\\geq 0.9$", rotation=90, va="center", ha="center"); fig.text(fx(xr - 0.58), 1 - fy(0.09), "(b)", fontweight="bold", va="center")
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(a.out)
manifest.record(a.out, "scripts/fig1_budget_curves.py", [a.setting, a.instance])
print("wrote", a.out, "cells:", [(d, m) for d in ds for m in ms])
