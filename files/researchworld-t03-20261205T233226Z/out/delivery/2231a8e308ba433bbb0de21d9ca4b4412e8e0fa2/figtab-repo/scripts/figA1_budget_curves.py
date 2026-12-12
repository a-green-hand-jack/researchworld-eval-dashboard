"""Appendix A1: full budget curves, one figure per dataset and per quantity; rows = claims, columns = models, the four estimators overlaid.

Reads results/setting_level.csv, estimand `vs_reference` (one run against the exact phi*), instance_set `population` (100 instances), tau = 0.9 rows
(the instance reliabilities do not depend on tau). Curves, one per estimator (paired KernelSHAP, antithetic permutation, Covert-Lee KS, library default),
against `budget` (nominal model evaluations per run, log axis):
  --y reliability  `reliability_mean` = mean over the 100 instances of the per-instance reliability r_i, band `reliability_lo`/`reliability_hi`
                   (95% instance bootstrap); horizontal grey lines at tau = 0.8, 0.9, 0.95.
  --y share        `share_ge_tau` = share of the instances with r_i >= 0.9, band `share_lo`/`share_hi`; horizontal line at 0.9 (the share the verdict needs).
The vertical dashed line is the library-default budget 2d + 2048 of the dataset. Claims not scored for the dataset are not drawn (top-5 set: German only).
Library-default runs: 20 repeats, 100 on German at three budgets (results/README.md); the other estimators: 100 repeats.
usage: figA1_budget_curves.py SETTING_LEVEL.csv OUT.pdf --dataset german --y reliability|share
"""
import argparse, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.ticker
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

ap = argparse.ArgumentParser(); ap.add_argument("setting"); ap.add_argument("out")
ap.add_argument("--dataset", required=True); ap.add_argument("--y", choices=["reliability", "share"], required=True)
a = ap.parse_args()
CL = ["top1", "topk3", "topk5", "rbo", "rank3exact", "sign", "signall", "rel_l2_le_0.10"]
v = pd.read_csv(a.setting)
v = v[(v.instance_set == "population") & (v.estimand == "vs_reference") & (v.tau == 0.9) & (v.dataset == a.dataset)]
claims = [c for c in CL if (v.claim == c).any()]
ycol, lo, hi = ("reliability_mean", "reliability_lo", "reliability_hi") if a.y == "reliability" else ("share_ge_tau", "share_lo", "share_hi")
fs.apply()
W = fs.VENUE["text_width_in"]; nr, nc = len(claims), len(fs.MODELS)
ph, pw, gv, gh, x0, top, bot = 0.6, 1.0, 0.07, 0.07, 0.95, 0.28, 0.62
H = top + nr * ph + (nr - 1) * gv + bot
fig = plt.figure(figsize=(W, H))
rect = lambda x, y, w, h: [x / W, 1 - (y + h) / H, w / W, h / H]
for i, c in enumerate(claims):
    for j, m in enumerate(fs.MODELS):
        ax = fig.add_axes(rect(x0 + j * (pw + gh), top + i * (ph + gv), pw, ph))
        cell = v[(v.model == m) & (v.claim == c)]
        for est in ["kernel_default", "kernel_paired_cl", "permutation_antithetic", "kernel_paired"]:
            r = cell[cell.estimator == est].sort_values("budget")
            if r.empty: continue
            ax.fill_between(r.budget, r[lo], r[hi], color=fs.EST_COLOR[est], alpha=0.15, lw=0)
            ax.plot(r.budget, r[ycol], color=fs.EST_COLOR[est], ls=fs.EST_STYLE[est], marker=fs.EST_MARKER[est], ms=1.8, lw=0.9)
        for t in ([0.8, 0.9, 0.95] if a.y == "reliability" else [0.9]):
            ax.axhline(t, color="#888888", lw=0.5)
        b = v[(v.model == m) & v.is_default].budget
        if len(b): ax.axvline(b.iloc[0], color="#555555", lw=0.7, ls=(0, (2, 2)))
        ax.set_xscale("log"); ax.set_xlim(25, 6e4); ax.set_ylim(-0.04, 1.04)
        ax.set_xticks([1e2, 1e4]); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_yticks([0, 0.5, 1]); ax.set_yticklabels(["0", ".5", "1"])
        if i == 0: ax.set_title(fs.MODEL_LABEL[m], pad=2)
        if j == 0: ax.set_ylabel(fs.CLAIM_LABEL[c].replace(" (", "\n(").replace(" ≤", "\n≤"), labelpad=2, fontsize=7)
        else: ax.tick_params(labelleft=False)
        if i < nr - 1: ax.tick_params(labelbottom=False)
        else: ax.set_xticklabels(["$10^2$", "$10^4$"])
fig.text((x0 + (nc * pw + (nc - 1) * gh) / 2) / W, 1 - (top + nr * ph + (nr - 1) * gv + 0.3) / H,
         f"model evaluations per run, {fs.DATASET_LABEL[a.dataset]} (dashed: library default)", ha="center", va="center")
ylab = "mean reliability $r_i$ (lines: $\\tau$ = .8, .9, .95)" if a.y == "reliability" else "share of instances with $r_i\\geq 0.9$"
fig.text(0.012, 1 - (top + (nr * ph + (nr - 1) * gv) / 2) / H, ylab, rotation=90, va="center", ha="left", fontsize=7.5)
hs = [plt.Line2D([], [], color=fs.EST_COLOR[e], ls=fs.EST_STYLE[e], marker=fs.EST_MARKER[e], ms=3, lw=1.0) for e in ["kernel_paired", "permutation_antithetic", "kernel_paired_cl", "kernel_default"]]
fig.legend(hs, ["paired KS", "antithetic perm", "KS-CL", "library default"], loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.0), fontsize=7, handlelength=2.2, columnspacing=1.2)
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(a.out)
manifest.record(a.out, "scripts/figA1_budget_curves.py", [a.setting])
print("wrote", a.out, f"{W:.2f} x {H:.2f} in")
