"""Fig. conditions (claim C4): (a) sparse history: a share of the historical (training) cells is dropped, k chosen among observed
benchmarks; (b-d) category targets: only the benchmarks of one task type are predicted and k are chosen among the benchmarks of the other types.

usage: python fig_conditions.py EXPERIMENT_REPO OUT_PDF [--dataset mteb_eng_v2] [--selectors random,greedyA_fa]
Reads results/curves_<dataset>.csv, FA predictor, metric rmse_std. (a) experiments random+tgt0.3 (dense) and
random+tgt0.3+hist{0.3,0.6,0.8}; (b-d) experiments random+type_<T>. Bands: 95% bootstrap over held-out models.
"""
import argparse, os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--dataset", default="mteb_eng_v2"); ap.add_argument("--selectors", default="random,greedyA_fa")
ap.add_argument("--metric", default="rmse_std")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
sels = a.selectors.split(",")
c = pd.read_csv(os.path.join(res, f"curves_{a.dataset}.csv"))
c = c[(c.metric == a.metric) & (c.predictor.isin(["fa", "mean"]))]
types = sorted(e.split("type_")[1] for e in c.experiment.unique() if "+type_" in e or e.startswith("random+type_"))
nrow = (1 + len(types) + 1) // 2
fig, axes = plt.subplots(nrow, 2, figsize=(5.5, 2.2 * nrow), sharey=True, squeeze=False)
axes = list(axes.flat)
for extra in axes[1 + len(types):]:
    extra.axis("off")
axes = axes[:1 + len(types)]
notes = []
# (a) sparsity
ax = axes[0]
dens = [("random+tgt0.3", "dense", 0.0)] + [(f"random+tgt0.3+hist{h}", f"{int(h * 100)}% dropped", h) for h in (0.3, 0.6, 0.8)]
cm = plt.get_cmap("viridis")(np.linspace(0.05, 0.85, len(dens)))
for col, (e, lab, h) in zip(cm, dens):
    for s, ls in zip(sels, ("--", "-")):
        u = c[(c.experiment == e) & (c.selector == s) & (c.predictor == "fa") & (c.k > 0)].sort_values("k")
        if u.empty:
            continue
        ax.plot(u.k, u.value, ls, color=col, lw=1.1, label=lab if s == sels[-1] else None)
    e_c = c[c.experiment == e]
    notes.append(f"{e}: n_seeds={int(e_c.n_seeds.min()) if len(e_c) else 0}")
ax.set_title("sparse history (share of history cells dropped)", fontsize=8)
hs, lb = ax.get_legend_handles_labels()
hs += [plt.Line2D([], [], color="0.3", ls="-"), plt.Line2D([], [], color="0.3", ls="--")]; lb += [style.SEL_NAME[sels[-1]], style.SEL_NAME[sels[0]]]
ax.legend(hs, lb, frameon=False, loc="upper right", ncol=2, handlelength=1.2, columnspacing=0.8, labelspacing=0.2, borderpad=0.1)
for ax, ty in zip(axes[1:], types):
    e = f"random+type_{ty}"
    for s in sels + ["greedyA_tgt"]:
        u = c[(c.experiment == e) & (c.selector == s) & (c.predictor == "fa") & (c.k > 0)].sort_values("k")
        if u.empty:
            continue
        col = style.SEL_COLOR[s]
        ax.plot(u.k, u.value, "-", color=col, marker=style.SEL_MARK[s], ms=2.8, lw=1.1, label=style.SEL_NAME[s])
        ax.fill_between(u.k, u.ci_lo, u.ci_hi, color=col, alpha=0.12, lw=0)
    m = c[(c.experiment == e) & (c.selector == "none") & (c.k == 0)]
    if len(m):
        ax.axhline(m.value.iloc[0], color="0.2", ls=":", lw=0.9)
    ax.set_title(f"targets: {ty.lower()} tasks (k from other types)", fontsize=8)
    ax.legend(frameon=False, loc="lower left", handlelength=1.5, labelspacing=0.2, borderpad=0.1)
    e_c = c[c.experiment == e]
    notes.append(f"{e}: n_seeds={int(e_c.n_seeds.min()) if len(e_c) else 0}")
for ax in axes:
    style.logk_axis(ax, 30); ax.set_ylim(0, 1.5)
for ax in axes[0::2]:
    ax.set_ylabel("held-out RMSE (std. units)")
for ax in axes[-2:]:
    ax.set_xlabel("benchmarks run, $k$")
fig.tight_layout(pad=0.3, w_pad=0.4)
fig.savefig(a.out)
style.provenance(a.repo, a.out, [f"curves_{a.dataset}.csv"], f"dataset={a.dataset}, predictor=fa, metric={a.metric}, selectors={sels} (a: dashed={sels[0]}, solid={sels[-1]}); " + "; ".join(notes))
