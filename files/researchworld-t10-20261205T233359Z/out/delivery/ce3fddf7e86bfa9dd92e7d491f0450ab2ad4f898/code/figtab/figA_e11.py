"""Fig A (figA_e11): can the L-only estimate of the floor ratio guide a practitioner? (quantile estimand, E11)
(a) L-only estimate of the floor ratio (cross-fitted, averaged over a cell's draws) vs the realised CalPPI / PPI++ width ratio of the same cell, identity line;
(b) per data set, mean absolute error of the estimate (averaged over the cell's draws; and one draw, as a practitioner holds it) against the two trivial predictors (the constant 1, the data set's mean realised ratio).
Reads results/e11_check_cells.csv, e11_quantile.csv (realised CI), e11_check.csv. Writes paper/figures/figA_e11.pdf (figure*, 6.75 in)."""
import sys, pathlib
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
style.apply()
cells = pd.read_csv(ROOT / "results/e11_check_cells.csv")
rq = pd.read_csv(ROOT / "results/e11_quantile.csv")[["dataset", "q", "n", "N", "realised_lo", "realised_hi"]]
cells = cells.merge(rq, on=["dataset", "q", "n", "N"], how="left")
chk = pd.read_csv(ROOT / "results/e11_check.csv")
REAL = ["acs_income", "california_housing", "census_income", "gene_expression"]
COL = {"acs_income": "#0072B2", "california_housing": "#D55E00", "census_income": "#009E73", "gene_expression": "#CC79A7"}
SYN = ["synth_lin", "synth_lin_het", "synth_lin_het2", "synth_tanh", "synth_sq", "synth_step_t5", "synthq_tanh_0.3", "synthq_tanh_0.5", "synthq_tanh_1.0", "synthq_tanh_2.0"]
SYN_COL = "0.35"
NAME = {"acs_income": "ACS income", "california_housing": "California housing", "census_income": "census income",
        "gene_expression": "gene expression", "synth_lin": "synth. linear", "synth_lin_het": "synth. linear, het.", "synth_lin_het2": "synth. linear, het. 2",
        "synth_tanh": "synth. tanh", "synth_sq": "synth. square", "synth_step_t5": "synth. step, $t_5$ noise",
        "synthq_tanh_0.3": "synth. tanh, noise 0.3", "synthq_tanh_0.5": "synth. tanh, noise 0.5", "synthq_tanh_1.0": "synth. tanh, noise 1.0", "synthq_tanh_2.0": "synth. tanh, noise 2.0",
        "pooled": "all cells"}
assert set(cells.dataset) <= set(REAL) | set(SYN), set(cells.dataset) - set(REAL) - set(SYN)

fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.TEXT_W, 4.1), gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.8, "bottom": 0.2, "top": 0.95})
lim = (0.5, 1.04)
ax.plot(lim, lim, color="0.3", lw=0.8, zorder=1)
for ds, d in cells.groupby("dataset"):
    real = ds in COL
    ax.errorbar(d.est_cellmean, d.realised_ratio, yerr=[d.realised_ratio - d.realised_lo, d.realised_hi - d.realised_ratio],
                fmt="D" if real else "o", color=COL.get(ds, SYN_COL), ms=3 if real else 2.2, mew=0, lw=0.5, ls="none", alpha=0.85 if real else 0.5, zorder=3 if real else 2)
ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")
ax.set_xlabel("L-only estimate of the floor ratio")
ax.set_ylabel("realised CalPPI / PPI++ width ratio")
ax.set_title("(a) one marker per cell and level", fontsize=8, loc="left")
h = [plt.Line2D([], [], marker="D", ls="", color=COL[d], ms=4, mew=0) for d in COL] + [plt.Line2D([], [], marker="o", ls="", color=SYN_COL, ms=3, mew=0)]
ax.legend(h, [{"california_housing": "Calif. housing", "gene_expression": "gene expr."}.get(d, NAME[d]) for d in COL] + ["synthetic (10)"], loc="upper left", frameon=False, handletextpad=0.1, labelspacing=0.15, fontsize=8, borderaxespad=0.1)

order = REAL + SYN + ["pooled"]
chk = chk.set_index("dataset").loc[order]
ys = np.arange(len(order))[::-1].astype(float)
ys[:len(REAL)] += 0.0
ARMS = [("cellmean", "estimate, averaged over draws", "o", "#0072B2", 0.18), ("single", "estimate, one draw", "s", "#56B4E9", 0.06),
        ("dsmean", "data set mean ratio (in-sample)", "^", "#E69F00", -0.06), ("const1", "constant 1 (no gap)", "x", "#666666", -0.18)]
for a, lab, mk, col, off in ARMS:
    v, lo, hi = chk[f"mae_{a}"].values, chk[f"mae_{a}_lo"].values, chk[f"mae_{a}_hi"].values
    bx.errorbar(v, ys + off, xerr=[np.maximum(v - lo, 0), np.maximum(hi - v, 0)], fmt=mk, color=col, ms=3, mew=0.9 if mk == "x" else 0, lw=0.7, capsize=0, ls="none", label=lab)
bx.set_xscale("log"); bx.set_xlim(0.003, 0.4)
bx.set_yticks(ys); bx.set_yticklabels([NAME[d] + (f" ({int(chk.loc[d, 'cells'])})" if d != "pooled" else f" ({int(chk.loc[d, 'cells'])})") for d in order])
bx.axhline(ys[len(REAL) - 1] - 0.5, color="0.5", lw=0.6); bx.axhline(0.5, color="0.5", lw=0.6)
bx.set_xlabel("mean absolute error vs realised ratio (95% CI over repetitions)")
bx.set_title("(b) error per data set (cells)", fontsize=8, loc="left")
bx.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, -0.12), fontsize=8, handletextpad=0.2, labelspacing=0.2, ncol=2, columnspacing=0.8)
fig.savefig(ROOT / "paper/figures/figA_e11.pdf")
print("cells", len(cells), "| MAE cellmean / single / const1 / dsmean per data set:")
for d in order: print(f"  {d:20s} {chk.loc[d,'mae_cellmean']:.4f} {chk.loc[d,'mae_single']:.4f} {chk.loc[d,'mae_const1']:.4f} {chk.loc[d,'mae_dsmean']:.4f}  estimable_cellmean={chk.loc[d,'estimable_cellmean']} estimable_single={chk.loc[d,'estimable_single']}")
