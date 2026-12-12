"""Fig. 4 (C2): bias against mean degree d (smooth forms; step), and bias floor against n with the SD.

Inputs (experiment-repo results/summary/): c2_vs_d_pooled_e2_bias.csv, c2_vs_d_pooled_e2b_step.csv (per graph, p,
form, nominal degree: bias, exact limit, bias_se pooled over k = 4 instances, R = replications over instances) and
c2_exact_e2_bias.csv (n sweep at fixed mean degree 10: per instance bias, sd, exact_bias, 400 replications each).
Rows used: estimator reg_frac, graph ER. (a) quad b = +1, sat, convex at p = 0.3; (b) step at t = 0.5 with p = 0.3
(far from t), 0.45 (near t), 0.5 (= t); (c) p = 0.3, forms quad, sat, convex, step at 0.5: |bias| solid, SD dashed.
Usage: python fig4_bias_dn.py SUMMARY_DIR OUTDIR
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter

sys.path.insert(0, os.path.dirname(__file__))
import pool
import style

NEED_D = ["graph", "p", "outcome", "estimator", "form", "par", "dnom", "k", "R", "bias", "exact", "bias_se"]
NEED_N = ["graph", "n", "mean_deg", "gseed", "p", "sweep", "outcome", "estimator", "R", "n_nan", "bias", "bias_se",
          "sd", "sd_se", "exact_bias"]
SMOOTH = [("quad_b1", "quadratic", "#0072B2", "o"), ("sat4", "saturating", "#D55E00", "s"),
          ("convex4", "convex", "#009E73", "^")]
STEP = [(0.3, "$p=0.3$ (far)", "#CC79A7", "o"), (0.45, "$p=0.45$ (near)", "#CC79A7", "s"),
        (0.5, "$p=t$", "#CC79A7", "^")]
NFORMS = SMOOTH + [("thresh0.5", "step at 0.5", "#CC79A7", "D")]


def dax(ax, ymax=None):
    ax.set_xscale("log", base=2)
    ax.xaxis.set_major_locator(FixedLocator([4, 8, 16, 32, 64, 128]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.axhline(0, color="0.6", lw=0.5, zorder=0)
    ax.set_xlabel("mean degree $d$")


def main():
    sdir, outdir = sys.argv[1], sys.argv[2]
    f_s, f_t, f_n = (os.path.join(sdir, f) for f in ["c2_vs_d_pooled_e2_bias.csv", "c2_vs_d_pooled_e2b_step.csv",
                                                       "c2_exact_e2_bias.csv"])
    s, t, e = pd.read_csv(f_s), pd.read_csv(f_t), pd.read_csv(f_n)
    for d, cols, f in ((s, NEED_D, f_s), (t, NEED_D, f_t), (e, NEED_N, f_n)):
        pool.need(d, cols, f)
    s = s[(s.estimator == "reg_frac") & (s.graph == "ER") & (s.p == 0.3)]
    t = t[(t.estimator == "reg_frac") & (t.graph == "ER") & (t.form == "thresh") & (t.par == 0.5)]
    e = e[(e.estimator == "reg_frac") & (e.graph == "ER") & (e.sweep == "n_fixed_deg") & (e.p == 0.3)]
    for d, cols, f in ((s, NEED_D, f_s), (t, NEED_D, f_t), (e, NEED_N, f_n)):
        pool.complete(d, cols, f)
    style.apply()
    fig, axes = plt.subplots(1, 3, figsize=(style.width(), 2.5), constrained_layout=True)
    ax = axes[0]
    for oc, lab, c, mk in SMOOTH:
        q = s[s.outcome == oc].sort_values("dnom")
        ax.plot(q.dnom, q.exact, color=c, lw=1.2)
        ax.errorbar(q.dnom, q.bias, yerr=q.bias_se, fmt=mk, color=c, ms=3.4, lw=0.8)
    dax(ax)
    ax.set_title("smooth forms, $p=0.3$")
    ax.set_ylabel("bias (est $-$ GATE)")
    ax = axes[1]
    for p, lab, c, mk in STEP:
        q = t[t.p == p].sort_values("dnom")
        ax.plot(q.dnom, q.exact, color=c, lw=1.2)
        ax.errorbar(q.dnom, q.bias, yerr=q.bias_se, fmt=mk, color=c, ms=3.4, lw=0.8, label=lab)
    dax(ax)
    ax.legend(loc="upper left", handletextpad=0.2, borderaxespad=0.1)
    ax.set_title("step at $t=0.5$")
    ax = axes[2]
    pl = pool.instances(e[e.outcome.isin([f[0] for f in NFORMS])], ["outcome", "n"], extra=["sd", "sd_se"])
    pl["sd_se"] = np.sqrt((e[e.outcome.isin([f[0] for f in NFORMS])].assign(_v=lambda x: x.sd_se ** 2)
                           .groupby(["outcome", "n"])._v.sum().values)) / pl.k
    for oc, lab, c, mk in NFORMS:
        q = pl[pl.outcome == oc].sort_values("n")
        ax.errorbar(q.n, q.bias.abs(), yerr=q.bias_se, fmt=mk + "-", color=c, ms=3.4, lw=1.0, elinewidth=0.8)
        ax.errorbar(q.n, q.sd, yerr=q.sd_se, fmt=mk, ls="--", color=c, mfc="white", ms=3.4, lw=1.0, elinewidth=0.8)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.xaxis.set_major_locator(FixedLocator([1250, 5000, 20000]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:g}k"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.yaxis.set_major_locator(FixedLocator([0.03, 0.1, 0.3]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("$n$ (mean degree 10)")
    ax.set_title("floor vs SD, $p=0.3$")
    ax.set_ylabel(r"$|$bias$|$ (solid), SD (dashed)")
    h = [Line2D([], [], color=c, marker=mk, ms=3.4, label=lab) for _, lab, c, mk in SMOOTH + NFORMS[3:]]
    h += [Line2D([], [], color="k", lw=1.2, label="exact limit"),
          Line2D([], [], color="k", marker="o", ls="--", mfc="white", ms=3.4, lw=1.0, label="SD")]
    fig.legend(handles=h, loc="outside lower center", ncol=6, columnspacing=0.8, handletextpad=0.3)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, "fig4_bias_dn.pdf"))
    rev = subprocess.check_output(["git", "-C", sdir, "rev-parse", "--short=12", "HEAD"], text=True).strip()
    ratio = {oc: round(float(q.sd.iloc[0] / q.sd.iloc[-1]), 2) for oc, q in pl.sort_values("n").groupby("outcome")}
    bias_ratio = {oc: round(float(abs(q.bias.iloc[-1]) / abs(q.bias.iloc[0])), 3)
                  for oc, q in pl.sort_values("n").groupby("outcome")}
    meta = {"inputs": [os.path.basename(f) for f in (f_s, f_t, f_n)], "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/fig4_bias_dn.py", "estimator": "reg_frac (pooled OLS, fraction feature)",
            "design": "bernoulli", "graph": "ER", "n_panels_ab": 5000, "nominal_degrees": sorted(s.dnom.unique().tolist()),
            "instances_per_point": int(s.k.max()), "R_over_instances_ab": int(s.R.min()),
            "n_values_c": sorted(e.n.unique().tolist()), "R_per_instance_c": int(e.R.min()),
            "sd_ratio_first_over_last_n": ratio, "abs_bias_last_over_first_n": bias_ratio,
            "max_abs_empirical_minus_exact_ab": round(float(max((s.bias - s.exact).abs().max(),
                                                                  (t.bias - t.exact).abs().max())), 4),
            "step_bias_at_d4_and_d128": {str(p): [round(float(q.sort_values("dnom").bias.iloc[0]), 2),
                                                  round(float(q.sort_values("dnom").bias.iloc[-1]), 2)]
                                         for p, q in t.groupby("p") if p in (0.3, 0.45, 0.5)},
            "smooth_bias_at_d4_and_d128": {o: [round(float(q.sort_values("dnom").bias.iloc[0]), 2),
                                               round(float(q.sort_values("dnom").bias.iloc[-1]), 2)]
                                           for o, q in s.groupby("outcome") if o in [f[0] for f in SMOOTH]},
            "note": "panel (c) draws |bias|; sign is in panel (a) and Fig. 3"}
    json.dump(meta, open(os.path.join(outdir, "fig4_bias_dn.json"), "w"), indent=1)
    print("wrote fig4_bias_dn.pdf")


if __name__ == "__main__":
    main()
