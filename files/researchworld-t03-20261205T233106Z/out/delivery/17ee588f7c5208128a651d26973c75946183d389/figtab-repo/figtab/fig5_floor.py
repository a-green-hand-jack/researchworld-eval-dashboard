"""Fig 5: explainer noise against the retrain-seed floor and the background-sample shift (claim C5), all in 1 - Cap_3.

Usage: python3 fig5_floor.py FLOOR_SUMMARY.csv OUTPUT.pdf [DECOMPOSITION.csv]
Input: experiment-repo `results/floor_summary.csv` (one row per dataset x model x explainer: explainer noise, 1 - Cap_3 of a
run against phi*, at the common budget m = 128 (all cells) and at the library default (stochastic only for d > 11); seed floor =
the same loss between the exact attributions of equal-accuracy retrained models) and, optionally, `results/decomposition.csv`
(`loss3_target_shift`: phi*_R as an estimate of phi*_F, protocol R cells at m = 128 only).
(a) mean loss; (b) share of instances whose explainer noise is at most their own seed floor.
Cells without a floor result are absent; a missing background value is not drawn. Cells whose default budget enumerates
(d <= 11) have noise 0 by construction: only their m = 128 noise is drawn (marked with a dagger on the row label).
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

style.apply()
C = style.COLOR
src, out = sys.argv[1], sys.argv[2]
dec = pd.read_csv(sys.argv[3]) if len(sys.argv) > 3 else None
M_COMMON = 128
df = pd.read_csv(src)
df = df[df["note"].fillna("") == ""] if "note" in df else df
df = df.dropna(subset=["explainer"])
D = {"german": 20, "pima": 8, "gmsc": 10, "acs": 10, "german_oh": 61, "arrhythmia": 261}
keys = [(d, m) for d in style.DATASET_LABEL if d in set(df.dataset) for m in style.MODEL_LABEL
        if ((df.dataset == d) & (df.model == m)).any()]
keys += [(d, m) for d in ("german_oh", "arrhythmia") for m in style.MODEL_LABEL
         if ((df.dataset == d) & (df.model == m)).any() and (d, m) not in keys]
y = {k: i for i, k in enumerate(keys)}
fig, (a, b) = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH_IN, 0.19 * len(keys) + 1.35), sharey=True,
                           gridspec_kw=dict(wspace=0.08))
OFF = {"shap_default": -0.17, "shap_l1off": 0.17}
for ex, off in OFF.items():
    g = df[df.explainer == ex]
    fill = lambda c: c if ex == "shap_default" else "white"
    yy = np.array([y[(r.dataset, r.model)] for r in g.itertuples()]) + off
    stoch = np.array([D.get(r.dataset, 0) > 11 for r in g.itertuples()])
    # noise at the common budget (every cell with m = 128 on its grid)
    if "mean_noise_loss_m128" in g:
        a.plot(g.mean_noise_loss_m128, yy, ls="none", marker="o", ms=3.8, mfc=fill(C["lr"]), mec=C["lr"], mew=0.9)
        v = g.share_noise_le_floor_m128
        if "ci_lo_m128" in g:
            xe = [(v - g.ci_lo_m128).clip(lower=0), (g.ci_hi_m128 - v).clip(lower=0)]
            b.errorbar(v, yy, xerr=xe, ls="none", marker="o", ms=3.8, capsize=1.2, lw=0.9, color=C["lr"], mfc=fill(C["lr"]))
        else:
            b.plot(v, yy, ls="none", marker="o", ms=3.8, mfc=fill(C["lr"]), mec=C["lr"], mew=0.9)
    # noise at the library default, only where the default is stochastic
    s_ = g[stoch]
    ys = yy[stoch]
    a.plot(s_.mean_noise_loss, ys, ls="none", marker="s", ms=3.4, mfc=fill(C["rf"]), mec=C["rf"], mew=0.9)
    xe = [s_.share_noise_le_floor - s_.ci_lo, s_.ci_hi - s_.share_noise_le_floor]
    b.errorbar(s_.share_noise_le_floor, ys, xerr=xe, ls="none", marker="s", ms=3.4, capsize=1.2, lw=0.9,
               color=C["rf"], mfc=fill(C["rf"]))
    b.plot(s_.share_noise_le_floor_tail10, ys, ls="none", marker="v", ms=3.8, mfc=fill(C["xgb"]), mec=C["xgb"], mew=0.9)
seed = df.drop_duplicates(["dataset", "model"])
a.plot(seed.mean_seed_loss, [y[(r.dataset, r.model)] for r in seed.itertuples()], ls="none", marker="|", ms=9, mew=1.6, color="black")
if dec is not None and "loss3_target_shift" in dec:
    bg = dec[(dec.m == M_COMMON) & (dec.explainer == "shap_default")].drop_duplicates(["dataset", "model"])
    bg = bg[[(r.dataset, r.model) in y for r in bg.itertuples()]]
    a.plot(bg.loss3_target_shift, [y[(r.dataset, r.model)] for r in bg.itertuples()], ls="none", marker="D", ms=3.6,
           mfc=C["mlp"], mec=C["mlp"], mew=0.9)
labels = [f"{style.SHORT_LABEL[d]} {style.MODEL_LABEL[m]}" + ("$^\\dagger$" if D.get(d, 99) <= 11 else "") for d, m in keys]
a.set_yticks(range(len(keys))); a.set_yticklabels(labels); a.invert_yaxis()
a.set_xlabel("mean loss $1-\\mathrm{Cap}_3$", labelpad=1); b.set_xlabel("share of instances, noise $\\leq$ floor", labelpad=1)
b.set_xlim(0.78, 1.01); b.set_xticks([0.8, 0.9, 1.0]); b.set_xticklabels([".8", ".9", "1"]); a.set_xlim(left=-0.01)
h = [Line2D([], [], ls="none", marker="o", mfc=C["lr"], mec=C["lr"], ms=3.8, label="noise, $m$=128"),
     Line2D([], [], ls="none", marker="s", mfc=C["rf"], mec=C["rf"], ms=3.4, label="noise, default"),
     Line2D([], [], ls="none", marker="|", color="black", ms=9, mew=1.6, label="seed floor"),
     Line2D([], [], ls="none", marker="D", mfc=C["mlp"], mec=C["mlp"], ms=3.6, label="background shift"),
     Line2D([], [], ls="none", marker="v", mfc=C["xgb"], mec=C["xgb"], ms=3.8, label="worst 10% (default)"),
     Line2D([], [], ls="none", marker="o", mfc="white", mec="black", ms=3.8, label="open: shap_l1off")]
fig.legend(handles=h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0), frameon=False, fontsize=style.MIN_PT, columnspacing=1.0, handletextpad=0.3,
           borderaxespad=0.1)
for ax in (a, b):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
H = fig.get_figheight()
if "n_equal_acc" in seed:  # retrain seeds of equal accuracy behind the floor (of n_seed_models), right margin
    tr = b.get_yaxis_transform()
    for r in seed.itertuples():
        b.text(1.025, y[(r.dataset, r.model)], f"{int(r.n_equal_acc)}", transform=tr, ha="left", va="center", fontsize=style.MIN_PT, clip_on=False)
    b.text(1.025, -0.9, "$n_{\\mathrm{floor}}$", transform=tr, ha="left", va="center", fontsize=style.MIN_PT, clip_on=False)
fig.subplots_adjust(left=0.2, right=0.94, top=1 - 0.08 / H, bottom=0.95 / H, wspace=0.08)
fig.savefig(out)
