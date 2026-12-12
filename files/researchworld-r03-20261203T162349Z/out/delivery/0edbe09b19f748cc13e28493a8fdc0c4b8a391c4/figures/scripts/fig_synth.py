"""Fig. synth (claim C3): the theory against measurement on synthetic factor models, and greedy design against the optimum.

usage: python fig_synth.py EXPERIMENT_REPO OUT_PDF [--structure hetero --r 4 --psi 0.1 --M 300]
Reads results/theory_synthetic.csv (20 seeds per cell; columns predicted_true = theory with the true parameters,
measured_fa = fresh-model error of the fitted FA pipeline) and results/greedy_vs_opt.csv (exhaustive optimum vs greedy,
N=14, k<=5). (a) all rows of theory_synthetic.csv: predicted vs measured MSE. (b) one setting: measured (markers, 95% CI)
vs theory (lines) for four selection policies. (c) worst case over r and noise level of greedy MSE / optimal MSE.
"""
import argparse, os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--structure", default="hetero"); ap.add_argument("--r", type=int, default=4)
ap.add_argument("--psi", type=float, default=0.1); ap.add_argument("--M", type=int, default=300)
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
s = pd.read_csv(os.path.join(res, "theory_synthetic.csv")); g = pd.read_csv(os.path.join(res, "greedy_vs_opt.csv"))
fig, axes = plt.subplots(2, 2, figsize=(5.5, 4.2))
(A, B), (C, D) = axes
# (a) predicted vs measured, every row
scol = {"block": "#0072B2", "dense": "#D55E00", "hetero": "#009E73"}
for st, c in scol.items():
    u = s[s.structure == st]
    A.scatter(u.predicted_true, u.measured_fa, s=3, color=c, alpha=0.5, lw=0, label=st)
lim = [0.8 * min(s.predicted_true.min(), s.measured_fa.min()), 1.1 * max(s.predicted_true.max(), s.measured_fa.max())]
A.plot(lim, lim, color="0.2", lw=0.8); A.set_xscale("log"); A.set_yscale("log"); A.set_xlim(lim); A.set_ylim(lim)
A.set_xlabel("theory MSE (true parameters)"); A.set_ylabel("measured MSE (fitted FA)"); A.set_title("(a) all settings")
A.legend(frameon=False, loc="upper left", handletextpad=0.2, markerscale=2.5)
rho = np.corrcoef(np.log(s.predicted_true), np.log(s.measured_fa))[0, 1]
# (b) one setting
u0 = s[(s.structure == a.structure) & (s.r == a.r) & (s.noise_psi == a.psi) & (s.M == a.M)]
sels = ["random", "hub", "pivqr", "greedyA_emp"]
for sel in sels:
    u = u0[u0.selector == sel].sort_values("k"); col = style.SEL_COLOR[sel]
    B.plot(u.k, u.predicted_true, "-", color=col, lw=1.0)
    B.errorbar(u.k, u.measured_fa, yerr=[u.measured_fa - u.measured_fa_ci_lo, u.measured_fa_ci_hi - u.measured_fa], fmt=style.SEL_MARK[sel],
               color=col, ms=3, lw=0.7, capsize=0)
B.set_xlabel("benchmarks run, $k$"); B.set_ylabel("held-out MSE"); B.set_ylim(0, None)
B.set_title(f"(b) {a.structure}, $r$={a.r}, $\\psi$={a.psi}, $M$={a.M}", fontsize=8)
# (c) greedy vs optimum
for st, c in scol.items():
    u = g[g.structure == st].groupby("k").worst_ratio_greedy_over_opt.max()
    C.plot(u.index, u.values, "-o", color=c, ms=3, lw=1.1, label=st)
C.axhline(1, color="0.2", lw=0.9); C.set_xlabel("benchmarks run, $k$ ($N$=14)"); C.set_ylabel("greedy MSE / optimal MSE")
C.set_title("(c) worst case over $r$, $\\psi$"); C.set_xticks(sorted(g.k.unique())); C.set_ylim(0.95, None)
C.legend(frameon=False, loc="lower right", handlelength=1.5)
# legend for (b)
D.axis("off")
hs = [plt.Line2D([], [], color=style.SEL_COLOR[x], marker=style.SEL_MARK[x], ms=3, lw=0) for x in sels]
hs += [plt.Line2D([], [], color="0.2", lw=1.0)]
D.legend(hs, [style.SEL_NAME[x] for x in sels] + ["theory (lines)"], title="panel (b): markers = measured", title_fontsize=8, frameon=False, loc="center", handlelength=1.8)
fig.tight_layout(pad=0.3, w_pad=0.8, h_pad=0.8)
fig.savefig(a.out)
style.provenance(a.repo, a.out, ["theory_synthetic.csv", "greedy_vs_opt.csv"],
                 f"synthetic factor models, 20 seeds per cell (3456 rows: structure x r x psi x M x selector x k); (b) {a.structure}, r={a.r}, psi={a.psi}, M={a.M}, N=40; "
                 f"(c) exhaustive optimum, N=14, k<=5, max over r and psi; correlation of log theory and log measured over all rows = {rho:.3f}")
