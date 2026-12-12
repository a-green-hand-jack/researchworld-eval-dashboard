"""Fig 4: does the budget needed follow non-additivity?
(a) synthetic family (experiment-repo results/e4a_cells.csv, 18 cells, d=12): log2 operating point of top1 at tau=0.9
    vs nonadd_1mR2 (1-R^2 of the additive fit), one marker per estimator; the band is the range of nonadd_1mR2
    of the real cells (h2_model_nonadd.csv); rho_S and its CI are the rows of e4a_association.csv.
(b) real cells (h2_model_nonadd.csv with operating_points_tidy.csv, estimator kernel_paired, top1, tau 0.9,
    vs_reference, population): operating point vs nonadd_1mR2, rho_S and CI from h2_cells.csv.
(c) per-instance interaction share vs r_i within each real cell (h2_instance.csv): partial Spearman given gap/sigma,
    median over the budgets at which it is defined, bars = min..max, per estimator.
usage: fig4_nonadditivity.py RESULTS_DIR OUT.pdf
"""
import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

R, out = sys.argv[1:3]
f = lambda n: os.path.join(R, n)
e4 = pd.read_csv(f("e4a_cells.csv")); ea = pd.read_csv(f("e4a_association.csv"))
na = pd.read_csv(f("h2_model_nonadd.csv")); h2c = pd.read_csv(f("h2_cells.csv"))
op = pd.read_csv(f("operating_points_tidy.csv")); hi = pd.read_csv(f("h2_instance.csv"))
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, NullLocator, FuncFormatter


def log2axis(ax):
    ax.set_yscale("log", base=2)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(round(v)):d}"))


fs.apply()
fig, axs = plt.subplots(1, 3, figsize=(fs.VENUE["text_width_in"], 2.55), gridspec_kw={"width_ratios": [1.15, 1, 0.9]})

# (a) synthetic
ax = axs[0]
lo, hi_ = na.nonadd_1mR2.min(), na.nonadd_1mR2.max()
ax.axvspan(lo, hi_, color="#DDDDDD", lw=0)
est_h = []
for code in ["ks", "perm", "ks_cl"]:
    est = fs.EST_CODE[code]
    x = e4[(e4.estimator_code == code) & (e4.claim == "top1") & (e4.tau == 0.9)]
    ax.scatter(x.nonadd_1mR2, x.op_ii_budget, s=14, color=fs.EST_COLOR[est], marker=fs.EST_MARKER[est],
               facecolors="none" if code == "ks_cl" else fs.EST_COLOR[est], linewidths=0.8)
    a_ = ea[(ea.estimator_code == code) & (ea.claim == "top1")].iloc[0]
    est_h.append(Line2D([], [], lw=0, marker=fs.EST_MARKER[est], ms=4, color=fs.EST_COLOR[est],
                        markerfacecolor="none" if code == "ks_cl" else fs.EST_COLOR[est],
                        label=f"{ {'ks': 'KS', 'perm': 'perm', 'ks_cl': 'KS-CL'}[code] } $\\rho$={a_.spearman_nonadd_vs_log2op:.2f} [{a_.ci_lo:.2f},{a_.ci_hi:.2f}]"))
ax.set_xlabel("non-additivity $1-R^2$"); ax.set_ylabel("operating point, top-1\n(evaluations)")
ax.set_title("(a) synthetic, $d$=12")
log2axis(ax)
# (b) real cells
ax = axs[1]
o = op[(op.estimator == "kernel_paired") & (op.claim == "top1") & (op.tau == 0.9) & (op.instance_set == "population")
       & (op.estimand == "vs_reference")].merge(na, on=["dataset", "model"])
for _, r in o.iterrows():
    ax.scatter(r.nonadd_1mR2, r.op_ii_budget, s=48 if r.dataset == "german" else 26, color=fs.MODEL_COLOR[r.model],
               marker=fs.DATASET_MARKER[r.dataset], linewidths=0.6, edgecolors="white")
ax.set_xlabel("non-additivity $1-R^2$"); ax.set_title("(b) real cells, KernelSHAP")
ax.set_ylabel("operating point, top-1\n(evaluations)")
log2axis(ax)
ax.set_xticks([0.0, 0.05, 0.10, 0.15])
c_ = h2c[(h2c.estimator == "kernel_paired") & (h2c.claim == "top1")].iloc[0]
ax.text(0.97, 0.03, f"$\\rho$={c_.spearman_nonadd_vs_log2op:.2f}\n[{c_.ci_lo:.2f}, {c_.ci_hi:.2f}]", transform=ax.transAxes, va="bottom", ha="right")
# (c) within-cell
ax = axs[2]
codes = ["ks", "perm", "ks_cl"]
for k, code in enumerate(codes):
    g = hi[hi.estimator_code == code].groupby(["dataset", "model"]).partial_spearman_given_z
    for (d, m), s in g:
        s = s.dropna()
        if s.empty: continue
        x = k + {"lr": -0.18, "rf": -0.06, "gb": 0.06, "mlp": 0.18}[m]
        ax.plot([x, x], [s.min(), s.max()], color=fs.MODEL_COLOR[m], lw=0.7, alpha=0.6)
        ax.scatter(x, s.median(), s=30 if d == "german" else 14, color=fs.MODEL_COLOR[m], marker=fs.DATASET_MARKER[d], linewidths=0.4, edgecolors="white", zorder=3)
ax.axhline(0, color=fs.INK, lw=0.6)
ax.set_xticks(range(len(codes))); ax.set_xticklabels(["KS", "perm.", "KS\nCL"])
ax.set_ylabel("partial Spearman,\ninteraction share vs $r_i$"); ax.set_title("(c) within cell")
# shared legend: models (colour) and datasets (marker)
h = [Line2D([], [], color=fs.MODEL_COLOR[m], lw=0, marker="o", ms=4, label=fs.MODEL_LABEL[m]) for m in fs.MODELS]
h += [Line2D([], [], color="#555555", lw=0, marker=fs.DATASET_MARKER[d], ms=4, label=fs.DATASET_LABEL[d].split(" ")[0])
      for d in fs.DATASETS if d in set(hi.dataset)]
h.append(Patch(facecolor="#DDDDDD", label="real cells in (a)"))
fig.legend(handles=est_h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.075), handletextpad=0.2, columnspacing=0.8, title=None)
fig.legend(handles=h, loc="lower center", ncol=len(h), bbox_to_anchor=(0.5, 0.0), handletextpad=0.2, columnspacing=1.0)
fig.tight_layout(rect=(0, 0.15, 1, 1))
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(out)
manifest.record(out, "scripts/fig4_nonadditivity.py", [f(n) for n in ["e4a_cells.csv", "e4a_association.csv", "h2_model_nonadd.csv", "h2_cells.csv", "operating_points_tidy.csv", "h2_instance.csv"]])
print("wrote", out)
