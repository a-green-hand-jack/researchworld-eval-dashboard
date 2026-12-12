"""Fig 2: operating-point map. Rows = (dataset, model) cells, columns = claims.

Cell text = `--col` (default `op_ii_budget`; `op_ii_budget_conservative` = smallest budget whose share interval lies above 0.90) of experiment-repo results/operating_points_tidy.csv, the smallest budget on the
grid (nominal model evaluations per instance) at which >= 90% of instances have per-instance reliability
>= tau (condition (ii)); colour = log2 of it. Marks, all from the files:
  <=   op_ii_budget is the smallest grid budget (the operating point is only bounded above by it);
  †    the interval of the instance share at that budget straddles 0.90 (`borderline` of setting_level.csv);
  ‡    op_ii_budget >= 2^d - 2 (exact enumeration needs no more evaluations than this budget);
  n.r. not reached within the grid;  -- the claim is not scored for that dataset (top-5 set: German only).
Right margin: the library-default budget 2d+2048 of the dataset and whether the library enumerates all coalitions there (d <= 11).
Rows use estimand vs_reference, instance_set population, one estimator and tau.
usage: fig2_operating_points.py SETTING_LEVEL.csv OPERATING_POINTS_TIDY.csv OUT.pdf [--est kernel_paired] [--tau 0.9] [--col op_ii_budget_conservative]
"""
import argparse, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

ap = argparse.ArgumentParser()
ap.add_argument("setting"); ap.add_argument("ops"); ap.add_argument("out")
ap.add_argument("--est", default="kernel_paired"); ap.add_argument("--set", default="population")
ap.add_argument("--claims", default="top1,topk3,topk5,rbo,rank3exact,sign,rel_l2_le_0.10")
ap.add_argument("--tau", type=float, default=0.9)
ap.add_argument("--col", default="op_ii_budget", choices=["op_ii_budget", "op_ii_budget_conservative"])
a = ap.parse_args()
claims = a.claims.split(",")

o = pd.read_csv(a.ops)
o = o[(o.estimator == a.est) & (o.instance_set == a.set) & (o.estimand == "vs_reference")
      & (o.tau == a.tau) & o.claim.isin(claims)]
s = pd.read_csv(a.setting)
s = s[(s.estimator == a.est) & (s.instance_set == a.set) & (s.estimand == "vs_reference") & (s.tau == a.tau)]
floor = s.groupby("dataset").budget.min()
rows = [(d, m) for d in fs.DATASETS for m in fs.MODELS if ((o.dataset == d) & (o.model == m)).any()]
lo, hi = np.log2(s.budget.min()), np.log2(s.budget.max())
cmap = plt.get_cmap("Blues"); norm = Normalize(lo - 1.5, hi + 0.5)
fs.apply()
W = fs.VENUE["text_width_in"]; rh = 0.178; lm, rm, tm = 0.72, 0.80, 0.40
H = tm + rh * len(rows) + 0.24
fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([lm / W, 0.24 / H, (W - lm - rm) / W, rh * len(rows) / H])
ax.set_xlim(0, len(claims)); ax.set_ylim(len(rows), 0)
ax.grid(False)
for sp in ax.spines.values(): sp.set_visible(False)
for i, (d, m) in enumerate(rows):
    for j, c in enumerate(claims):
        r = o[(o.dataset == d) & (o.model == m) & (o.claim == c)]
        if r.empty:
            ax.text(j + .5, i + .52, "\u2013\u2013", ha="center", va="center", color="#888888"); continue
        b = r[a.col].iloc[0]
        if np.isnan(b):
            ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor="#EEEEEE", edgecolor="white", lw=1.2,
                                       hatch="////", linewidth=1.2))
            ax.text(j + .5, i + .52, "n.r.", ha="center", va="center", color=fs.INK)
            continue
        col = cmap(norm(np.log2(b)))
        ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=col, edgecolor="white", lw=1.2))
        t = f"{int(b)}"
        if b <= floor[d]: t = "\u2264" + t
        sr = s[(s.dataset == d) & (s.model == m) & (s.claim == c) & (s.budget == b)]
        if a.col == "op_ii_budget" and len(sr) and bool(sr.borderline.iloc[0]): t += "\u2020"
        if b >= 2 ** fs.DATASET_D[d] - 2: t += "\u2021"
        ax.text(j + .5, i + .52, t, ha="center", va="center", fontsize=7.5,
                color="white" if norm(np.log2(b)) > 0.55 else fs.INK)
ax.set_xticks(np.arange(len(claims)) + .5)
SHORT = {"top1": "top-1\nfeature", "topk3": "top-3\nset", "rbo": "top-3 order\n(RBO)", "rank3exact": "exact\ntop-3 order",
         "sign": "sign", "signall": "all\nsigns", "rel_l2_le_0.10": "rel. L2\n\u2264 0.10", "topk5": "top-5\nset"}
ax.set_xticklabels([SHORT[c] for c in claims])
ax.xaxis.tick_top(); ax.tick_params(length=0, pad=1.5)
ax.set_yticks(np.arange(len(rows)) + .5)
ax.set_yticklabels([f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}" for d, m in rows])
# right margin: default budget and whether the library enumerates (d <= 11)
for d in fs.DATASETS:
    idx = [i for i, (dd, _) in enumerate(rows) if dd == d]
    if not idx: continue
    db = int(s[(s.dataset == d) & s.is_default].budget.iloc[0])
    ax.text(len(claims) + 0.12, (idx[0] + idx[-1]) / 2 + 0.55, f"default {db}\n" + ("library exact" if 2 ** fs.DATASET_D[d] - 2 <= db else "sampled"),
            ha="left", va="center", fontsize=7.5)
    ax.plot([len(claims) + 0.05] * 2, [idx[0] + 0.1, idx[-1] + 0.95], color="#888888", lw=0.8, clip_on=False)
fig.text(0.012, 0.02, "\u2264 grid floor   \u2020 share interval straddles 0.90   \u2021 \u2265 2$^d$\u22122 (enumeration cheaper)   n.r. not reached   \u2013\u2013 not scored",
         ha="left", va="bottom", fontsize=7)
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(a.out)
manifest.record(a.out, "scripts/fig2_operating_points.py", [a.setting, a.ops])
print("wrote", a.out, len(rows), "rows")
