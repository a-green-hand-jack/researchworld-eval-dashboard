"""Fig. 7 (appendix, C6): pairwise ranking accuracy by true-score gap, per regime, at one budget. Top: level; bottom: difference to the random subset mean on the same benchmarks (paired, benchmark-mean).

Share of pairs per bin: results/pair_accuracy.csv (printed under the bin label).
Input: results/rank.csv (12_per_model_rank.py). For each regime, the fraction of model pairs whose estimated order matches the true order,
by the bin of their true accuracy gap (pair_acc_<bin>); unweighted mean over the benchmarks that have the cell; 0.5 = chance.
Bottom row from results/rank_vs_random.csv (16_rank_vs_random.py) when present: mean over benchmarks of the per-benchmark difference to
srs|mean (same splits), with the 95% bootstrap interval over benchmarks drawn only when at least 8 benchmarks contribute (k_bench >= 8);
without it, the difference is recomputed here from rank.csv and is descriptive only.
Third row (results/pair_reference.csv, script 28): pooled observed accuracy minus the independent-errors reference Phi(g / sqrt(r_i^2 + r_j^2)),
r = the target's own RMSE over the draws (ref_target), for the methods of that file. Both terms are pooled over benchmarks and pairs, so the row compares
like with like; the top row is the unweighted mean over benchmarks and is not drawn against the reference (they differ by up to 0.02). The reference assumes
independent, mean-zero, normal errors, and its RMSE includes the seed-level bias. Open markers (results/pair_reference_corr.csv, script 30): the same observed
accuracy minus the reference with the measured cross-target error correlation rho (Phi(g / sqrt(r_i^2 + r_j^2 - 2 rho r_i r_j))), one rho per method, regime and n.
usage: python3 figures/fig_ranking.py [RESULTS_DIR] [OUT_DIR] [n]
"""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[3]) if len(sys.argv) > 3 else 50
df = load.read("rank.csv", rdir)
rvr = load.read("rank_vs_random.csv", rdir) if os.path.exists(os.path.join(rdir, "rank_vs_random.csv")) else None
if rvr is not None:
    rvr = rvr[rvr.bench == "ALL"]
pc = load.read("pair_reference_corr.csv", rdir) if os.path.exists(os.path.join(rdir, "pair_reference_corr.csv")) else None   # reference with the measured error correlation
pa = load.read("pair_accuracy.csv", rdir) if os.path.exists(os.path.join(rdir, "pair_accuracy.csv")) else None   # share of pairs per gap bin
pr = load.read("pair_reference.csv", rdir) if os.path.exists(os.path.join(rdir, "pair_reference.csv")) else None
style.apply()
BINS = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
BUNDLES = [("srs", "mean", dict(color=style.REF_COLOR, marker="x", label="random subset mean")),
           ("neyman", "diff_src", style.METHOD["diff_src"]), ("neyman", "diff_lr", style.METHOD["diff_lr"]),
           ("srs", "pred_lr", style.METHOD["pred_lr"]), ("srs", "ridge", style.METHOD["ridge"]),
           ("srs", "gpirt_lr", style.METHOD["gpirt_lr"])]
regimes = [r for r in ("iid", "frontier", "family") if r in set(df.regime)]
nrow = 3 if pr is not None else 2
fig, axs = plt.subplots(nrow, len(regimes), figsize=(style.TEXT_WIDTH_IN, 3.9 if nrow == 2 else 5.4), sharey="row")
axs = np.atleast_2d(axs)
axes = axs[0]
x = np.arange(len(BINS))
used = []
for ax, r in zip(axes, regimes):
    ax.axhline(0.5, color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)), zorder=1)
    base = df[(df.regime == r) & (df.n == N) & (df.selection == "srs") & (df.estimator == "mean")]
    ax2 = axs[1][list(axes).index(ax)]
    ax2.axhline(0, color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)), zorder=1)
    for i, (sel, est, st) in enumerate(BUNDLES):
        g = df[(df.regime == r) & (df.n == N) & (df.selection == sel) & (df.estimator == est)]
        if g.empty:
            continue
        y = [g[f"pair_acc_{b}"].mean() for b in BINS]
        ax.plot(x + (i - (len(BUNDLES) - 1) / 2) * 0.05, y, color=st["color"], marker=st["marker"], ms=4, lw=0.8, zorder=3)
        xx = x + (i - (len(BUNDLES) - 1) / 2) * 0.05
        if est != "mean" and rvr is not None:
            d = rvr[(rvr.regime == r) & (rvr.n == N) & (rvr.method == f"{sel}|{est}")]
            if not d.empty:
                d = d.iloc[0]
                y2 = np.array([d[f"pair_acc_{b}_d"] for b in BINS], float)
                ax2.plot(xx, y2, color=st["color"], marker=st["marker"], ms=4, lw=0.8, zorder=3)
                if d.k_bench >= 8:
                    lo = np.array([d[f"pair_acc_{b}_d_lo"] for b in BINS], float); hi = np.array([d[f"pair_acc_{b}_d_hi"] for b in BINS], float)
                    ax2.errorbar(xx, y2, yerr=[y2 - lo, hi - y2], fmt="none", ecolor=st["color"], elinewidth=0.8, capsize=1.2, zorder=2)
        elif est != "mean" and not base.empty:  # same benchmarks and splits: difference of the benchmark-mean levels
            bb = base.set_index("bench"); gg = g.set_index("bench"); common = gg.index.intersection(bb.index)
            ax2.plot(xx, [(gg.loc[common, f"pair_acc_{b}"] - bb.loc[common, f"pair_acc_{b}"]).mean() for b in BINS],
                     color=st["color"], marker=st["marker"], ms=4, lw=0.8, zorder=3)
        if (sel, est) not in used:
            used.append((sel, est))
    ax.set_xticks(x); ax.set_xticklabels([])
    lab = [b.replace("-", "–") for b in BINS]
    if pa is not None:   # share of the pairs in each gap bin (pooled over benchmarks), printed under the bin
        sh = pa[(pa.regime == r) & (pa.n == N) & (pa.method == "neyman|diff_src")].set_index("gap_bin").share_of_pairs
        lab = [f"{l} ({100 * sh[b]:.0f}%)" if b in sh.index else l for l, b in zip(lab, BINS)]
    ci = list(axes).index(ax)
    last = axs[nrow - 1][ci]
    if nrow == 3:   # independent-errors reference: pooled observed minus reference, same aggregation
        ax3 = axs[2][ci]
        ax3.axhline(0, color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)), zorder=1)
        ax2.set_xticks(x); ax2.set_xticklabels([])
        for i, (sel, est, st) in enumerate(BUNDLES):
            q = pr[(pr.regime == r) & (pr.n == N) & (pr.method == f"{sel}|{est}")].set_index("gap_bin")
            if q.empty:
                continue
            ax3.plot(x + (i - (len(BUNDLES) - 1) / 2) * 0.05, [q.loc[b, "observed"] - q.loc[b, "ref_target"] for b in BINS],
                     color=st["color"], marker=st["marker"], ms=4, lw=0.8, zorder=3)
            if pc is not None:   # same points against the reference with the measured cross-target error correlation: open markers
                qc = pc[(pc.regime == r) & (pc.n == N) & (pc.method == f"{sel}|{est}")].set_index("gap_bin")
                if not qc.empty:
                    ax3.plot(x + (i - (len(BUNDLES) - 1) / 2) * 0.05, [qc.loc[b, "observed"] - qc.loc[b, "ref_corr"] for b in BINS],
                             color=st["color"], marker=st["marker"], ms=4, lw=0, mfc="white", mew=0.8, zorder=4)
    last.set_xticks(x); last.set_xticklabels(lab, rotation=45, ha="right")
    ax.set_title(style.REGIME_TITLE[r], pad=3)
    last.set_xlabel("true accuracy gap (share of pairs)" if r == regimes[len(regimes) // 2] else "")
axes[0].set_ylabel("pairwise accuracy")
axs[1][0].set_ylabel("minus random mean")
if nrow == 3:
    axs[2][0].set_ylabel("minus reference")
h = [Line2D([], [], color=st["color"], marker=st["marker"], ms=4.5, lw=0.8, label=st["label"] + (" [Neyman]" if sel == "neyman" else ""))
     for sel, est, st in BUNDLES if (sel, est) in used]
h.append(Line2D([], [], color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)),
                label="reference: chance 0.5 (top), 0 (middle, bottom)" if nrow == 3 else "chance 0.5 (top); random mean 0 (bottom)"))
if nrow == 3 and pc is not None:
    h.append(Line2D([], [], color="0.3", marker="o", ms=4.5, lw=0.8, label="bottom, filled: independent errors"))
    h.append(Line2D([], [], color="0.3", marker="o", ms=4.5, lw=0, mfc="white", mew=0.8, label="bottom, open: measured correlation"))
style.legend_below(fig, h, 2, 1.2, 0.5)
fig.subplots_adjust(left=0.115, right=0.995, top=0.955 if nrow == 3 else 0.94, bottom=0.23 if nrow == 3 else 0.26, wspace=0.08, hspace=0.12)
style.save(fig, os.path.join(out, f"fig_ranking_n{N}.pdf"))
print(f"wrote fig_ranking_n{N}.pdf")
