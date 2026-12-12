"""Fig. 3 and theory tables: (a) synthetic factor-model worlds, measured vs closed-form MSE of random selection;
(b) the same on real matrices (fitted FA, family-grouped folds); (c) adaptivity check; (d) finite-M inflation.
Writes figures/fig3_theory.pdf, results/tables/theory_*.csv."""
import sys, os, glob; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
TH = os.path.join(ROOT, "results", "theory")
syn = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(TH, "synth_seed*.csv")))])
R = syn[syn.sel == "random"].copy()
fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.35))
# (a) exact Bayes MSE averaged over random S (Prop. 1) vs measured (true parameters) and the asymptotic lower bound of Prop. 3
H = R[R.het == 0]
cols = {1: "#0072B2", 3: "#E69F00", 5: "#D55E00"}
for r, c in cols.items():
    x = H[(H.r == r) & (H.snr == 1.0) & (H.M == 2000)].groupby("k")[["measured_trueparams", "theory", "asym", "floor"]].mean()
    ax[0].plot(x.index, x.theory, color=c, lw=1.0, label=f"r={r}")
    ax[0].plot(x.index, x.measured_trueparams, color=c, marker="o", ls="none", ms=3, mfc="none")
    ax[0].plot(x.index, x.asym, color=c, lw=0.8, ls="--")
ax[0].axhline(1.0, color="#555555", lw=0.5, ls=":")
ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xlabel("benchmarks run, k"); ax[0].set_ylabel("MSE on the rest (noise units)")
ax[0].set_title("(a) random S, SNR 1\nline: Prop. 1, o: measured, --: Eq. (1)", fontsize=6.3)
ax[0].legend(frameon=False, loc="upper right", fontsize=6)
from matplotlib.ticker import ScalarFormatter, FixedLocator
ax[0].set_yticks([1, 2, 3, 4]); ax[0].yaxis.set_major_formatter(ScalarFormatter()); ax[0].yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
# (b) inflation of measured over formula vs M (fitted parameters)
H = H.assign(ratio=H.measured / H.theory)
for M, c in zip([30, 60, 120, 500, 2000], ["#D55E00", "#E69F00", "#009E73", "#56B4E9", "#0072B2"]):
    x = H[H.M == M].groupby("k").ratio.mean()
    ax[1].plot(x.index, x.values, color=c, marker="o", ms=2.5, label=f"M={M}")
ax[1].axhline(1, color="#555555", lw=0.5); ax[1].set_xscale("log"); ax[1].set_xlabel("benchmarks run, k"); ax[1].set_ylabel("measured / Prop. 1")
ax[1].set_title("(b) FA fitted on M history models\n(synthetic, mean of 20 worlds)", fontsize=6.3); ax[1].set_ylim(0.995, 1.24); ax[1].legend(frameon=False, ncol=3, loc="upper left", fontsize=5.5, columnspacing=0.8, handlelength=1.2)
# (c) real matrices: measured vs model-implied MSE (r=3, fitted FA, random S)
rows = []
SC = dict(zip(SUITES, ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#000000", "#999999", "#F0E442"]))
for f in sorted(glob.glob(os.path.join(TH, "real_*.csv"))):
    d = pd.read_csv(f); s = d.suite[0]
    x = d[d.r == 3].groupby("k")[["predicted", "measured"]].mean()
    for k, r_ in x.iterrows(): rows.append(dict(suite=s, k=k, predicted=r_.predicted, measured=r_.measured))
    ax[2].plot(x.predicted, x.measured, marker="o", ms=1.8, lw=0.7, color=SC[s], label=LABEL[s])
real = pd.DataFrame(rows); real.to_csv(os.path.join(TAB, "theory_real_r3.csv"), index=False)
lim = [0, max(real.predicted.max(), real.measured.max()) * 1.05]
ax[2].plot(lim, lim, color="#555555", lw=0.6); ax[2].set_xlim(lim); ax[2].set_ylim(lim)
ax[2].set_xlabel("model-implied MSE (r=3)"); ax[2].set_ylabel("measured MSE, held-out models")
ax[2].set_title("(c) real matrices, random S\n(one line per suite; k varies)", fontsize=6.3)
h, l = ax[2].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=5.8, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.1, 1, 1)); fig.savefig(os.path.join(FIG, "fig3_theory.pdf"))
# tables
tab = R[R.het == 0].assign(ratio=lambda x: x.measured / x.theory, ratio_true=lambda x: x.measured_trueparams / x.theory)
asy = R[(R.het == 0) & (R.M == 2000)].assign(ratio=lambda x: x.asym / x.theory).groupby(["r", "snr", "k"]).ratio.mean().unstack("k"); asy.to_csv(os.path.join(TAB, "theory_asym_over_exact.csv"))
tab.groupby("M")[["ratio", "ratio_true"]].agg(["mean", "std"]).to_csv(os.path.join(TAB, "theory_finiteM.csv"))
het = R[R.het > 0].assign(ratio_true=lambda x: x.measured_trueparams / x.theory)
het.groupby("M").ratio_true.agg(["mean", "std"]).to_csv(os.path.join(TAB, "theory_heterogeneous.csv"))
opt = syn[syn.het > 0].groupby(["sel", "k"]).measured.mean().unstack("sel"); opt.to_csv(os.path.join(TAB, "theory_design_gain.csv"))
ad = pd.read_csv(os.path.join(TH, "adaptive.csv")).groupby("k").mean().drop(columns="world"); ad.to_csv(os.path.join(TAB, "theory_adaptive.csv"))
print(ad.round(3)); print(tab.groupby("M")[["ratio", "ratio_true"]].mean().round(3))
print("real ratio measured/predicted (r=3) by k:\n", (real.assign(q=real.measured / real.predicted).pivot_table(index="suite", columns="k", values="q")[[1, 3, 8, 16]]).round(2))
