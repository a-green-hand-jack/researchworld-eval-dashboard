"""Fig 1 (claim C1): the mean hides a tail; single-run reliability at the shipped default is instance- and dimension-dependent.

(a) ECDF over instances of r_3 (share of R reruns whose top-3 set equals phi*'s), shipped default KernelSHAP (shap
    KernelExplainer as shipped), model seed 0, all cells whose default is not exact; dot on the axis = mean r_3.
    Light curves with hollow dots = the 4x-budget arm (Kernel without l1, German d=20, 30 instances, R=10).
(b) share of instances reliable (r_3 >= 0.95, R=20 reruns, 95% bootstrap CI over instances) vs d along the German
    feature-subset curve (d varied within one dataset), for the shipped default, Kernel without l1 and Covert-Lee at the same
    budget; XGBoost and MLP (the d=12 XGBoost cell is missing).  y axis starts at 0.7.
Inputs: results/summary/inst_stats.parquet, cells_cis.csv.  Output: figures/fig1_tail.pdf
"""
import sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as fs
from data import read, need

K, EXPL = 3, "shapKdef"
ARMS = ("shapKdef", "shapK", "covK")
ARM_COLOR = {"shapKdef": "#000000", "shapK": "#56B4E9", "covK": "#E69F00"}
ARM_LABEL = {"shapKdef": "shipped default", "shapK": "Kernel, no $\\ell$1", "covK": "Cov.--Lee"}


def main(out):
    fs.apply()
    st = read("inst_stats.parquet")
    ci = read("cells_cis.csv")
    need(st, ["dataset", "model", "model_seed", "cell", "explainer", "budget_mult", "k", "instance_id", "r_exact"], "inst_stats")
    need(ci, ["cell", "dataset", "d", "model", "model_seed", "explainer", "budget_mult", "k", "n_inst", "rel05", "rel05_lo", "rel05_hi", "ref_kind"] if "ref_kind" in ci else
         ["cell", "dataset", "d", "model", "model_seed", "explainer", "budget_mult", "k", "n_inst", "rel05", "rel05_lo", "rel05_hi"], "cells_cis")
    ci = ci[(ci.k == K) & (ci.explainer == EXPL) & (ci.model_seed == 0) & ~ci.cell.str.endswith("_hi")]
    st = st[(st.k == K) & (st.explainer == EXPL) & (st.model_seed == 0) & ~st.cell.str.endswith("_hi")]
    st = st[st.cell.isin(ci.cell)]
    # 4x budget: German d=20 only (30 instances, R=10); the shipped default was run at 1x, so the 4x arm is Kernel without l1
    st4 = read("inst_stats.parquet")
    st4 = st4[(st4.k == K) & (st4.explainer == "shapK") & (st4.model_seed == 0) & st4.cell.str.endswith("_hi") & np.isclose(st4.budget_mult, 4.0)]

    fig, (a, b) = plt.subplots(1, 2, figsize=(fs.FULL, 2.7), gridspec_kw={"width_ratios": [1.1, 1]})
    # (a) cells with non-enumerable default only (german d=20, acspub, arrhythmia): others are exact (r=1)
    for ds in ("german", "acspub", "arrhythmia"):
        for m in ("lr", "gbdt", "mlp", "rf"):
            g = st[(st.dataset == ds) & (st.model == m)]
            if g.empty:
                continue
            r = np.sort(g.r_exact.values)
            sty = fs.MODEL_STYLE[m]
            a.step(r, np.arange(1, len(r) + 1) / len(r), where="post", color=fs.DATASET_COLOR[ds], ls=sty["ls"], lw=1.1)
            a.plot(r.mean(), 0.0, marker=sty["marker"], color=fs.DATASET_COLOR[ds], ms=4, clip_on=False, zorder=5, mec="white", mew=0.4)
    for m in ("lr", "gbdt", "mlp"):
        g = st4[(st4.dataset == "german") & (st4.model == m)]
        if g.empty:
            continue
        r = np.sort(g.r_exact.values)
        sty = fs.MODEL_STYLE[m]
        a.step(r, np.arange(1, len(r) + 1) / len(r), where="post", color=fs.DATASET_COLOR["german"], ls=sty["ls"], lw=0.8, alpha=0.55)
        a.plot(r.mean(), 0.0, marker=sty["marker"], mfc="white", color=fs.DATASET_COLOR["german"], ms=4, clip_on=False, zorder=5, mew=0.8)
    a.set(xlabel=f"per-instance $r_{K}$ (share of reruns with correct top-{K})", ylabel="share of instances (ECDF)", xlim=(0, 1.0), ylim=(0, 1.0))
    # (b) reliable share vs d along the German feature-subset curve, three arms at the same budget (1x the shipped default's
    # coalitions); other datasets: shipped default only, grey hollow markers (d confounded with dataset)
    cia = read("cells_cis.csv")
    cia = cia[(cia.k == K) & (cia.model_seed == 0) & ~cia.cell.str.endswith("_hi") & np.isclose(cia.budget_mult, 1.0)]
    off = {"shapKdef": -0.22, "shapK": 0.0, "covK": 0.22}   # additive x dodge (in d) so equal values stay readable
    for ex in ARMS:
        for m in ("gbdt", "mlp"):
            g = cia[cia.dataset.str.startswith("german") & (cia.model == m) & (cia.explainer == ex)].sort_values("d")
            if g.empty:
                continue
            sty = fs.MODEL_STYLE[m]
            b.errorbar(g.d + off[ex], g.rel05, yerr=[g.rel05 - g.rel05_lo, g.rel05_hi - g.rel05], color=ARM_COLOR[ex], marker=sty["marker"], ms=3.3,
                       ls=sty["ls"], lw=0.9, capsize=1.5, elinewidth=0.6)
    b.axvline(11.5, color="0.7", lw=0.6, ls=":")
    b.text(11.2, 0.705, "default\nexact$\\leftarrow$", ha="right", va="bottom", fontsize=7, color="0.35")
    b.set(xlabel="number of features $d$ (German subsets)", ylabel=f"share reliable ($r_{K}\\geq0.95$, $R$=20)", ylim=(0.7, 1.02), xlim=(7.2, 21))
    b.set_xticks([8, 12, 16, 20])
    dsets = ("german", "acspub", "arrhythmia")
    h = [plt.Line2D([], [], color=fs.DATASET_COLOR[d], lw=2.5) for d in dsets]
    l = [fs.DATASET_LABEL[d].split(" (")[0] for d in dsets]
    h += [plt.Line2D([], [], color="0.3", ls=fs.MODEL_STYLE[m]["ls"], marker=fs.MODEL_STYLE[m]["marker"], ms=3.5) for m in ("lr", "gbdt", "mlp", "rf")]
    l += [fs.MODEL_LABEL[m] for m in ("lr", "gbdt", "mlp", "rf")]
    h.append(plt.Line2D([], [], color=fs.DATASET_COLOR["german"], lw=0.8, alpha=0.55, marker="o", mfc="white", ms=3.5))
    l.append("(a) 4$\\times$ budget, no $\\ell$1, $n$=30")
    h += [plt.Line2D([], [], color=ARM_COLOR[e], lw=2.5) for e in ARMS]
    l += ["(b) " + ARM_LABEL[e] for e in ARMS]
    fig.legend(h, l, loc="outside lower center", ncol=5, fontsize=7, handlelength=2.0, columnspacing=0.9, labelspacing=0.25)
    for ax, t in ((a, "(a)"), (b, "(b)")):
        ax.set_title(t, loc="left")
    print("fig1", fs.save(fig, out, fs.FULL))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fig1_tail.pdf")
