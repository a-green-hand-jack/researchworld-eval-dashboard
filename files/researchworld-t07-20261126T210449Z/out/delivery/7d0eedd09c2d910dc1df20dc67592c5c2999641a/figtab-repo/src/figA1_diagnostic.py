"""Appendix figure: the source-only diagnostic (K2) against the realised rho^2, one panel per benchmark, with the random-pseudo-test control.
One point per fold (regression on source solve rate). Per-benchmark panels show both the level differences between benchmarks and the
variation within a benchmark; no correlation is computed here (the within-benchmark statistics are analysis's, mechanism_k2_demeaned.csv).
Reads diagnostic_folds_nondegenerate (the folds and test models of the K2 statistics in the Outline)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import figstyle, common
figstyle.apply()

data_dir, out = sys.argv[1], sys.argv[2]
df = common.read(data_dir, "diagnostic_folds_nondegenerate.csv")
benches = sorted(df.bench.unique())
assert len(benches) == 7
NAME = {"arc_challenge": "ARC-Challenge", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro", "musr": "MuSR",
        "openllm_math": "MATH (Open LLM)"}
XL, YL = (0, 0.6), (0, 0.6)

fig, axs = plt.subplots(2, 4, figsize=(figstyle.FULL_W, 3.1), sharex=True, sharey=True)
for ax, b in zip(axs.flat, benches):
    x = df[df.bench == b]
    ax.scatter(x.rho2_s, x.pseudo_top_s, s=7, marker="o", facecolor="0.15", edgecolor="0.15", lw=0.4, alpha=0.7)
    ax.scatter(x.rho2_s, x.pseudo_rand_s, s=7, marker="s", facecolor="none", edgecolor="0.55", lw=0.6)
    ax.plot(XL, XL, color="0.5", lw=0.6)
    ax.set_xlim(*XL); ax.set_ylim(*YL)
    ax.set_title(f"{NAME.get(b, b)} ({len(x)})", fontsize=7.5, pad=2)
    ax.set_xticks([0, 0.3, 0.6]); ax.set_xticklabels(["0", ".3", ".6"]); ax.set_yticks([0, 0.3, 0.6]); ax.set_yticklabels(["0", ".3", ".6"])
last = axs.flat[7]; last.axis("off")
assert df[["rho2_s", "pseudo_top_s", "pseudo_rand_s"]].max().max() < XL[1]   # nothing off the axes
h = [plt.Line2D([], [], ls="", marker="o", mfc="0.15", mec="0.15", ms=3.5, label="Strongest-10% sources\nas pseudo-test"),
     plt.Line2D([], [], ls="", marker="s", mfc="none", mec="0.55", ms=3.5, label="Random 10% of sources\n(control)"),
     plt.Line2D([], [], color="0.5", lw=0.8, label="Equal")]
last.legend(handles=h, loc="center", bbox_to_anchor=(0.5, 0.5), frameon=False, fontsize=figstyle.MIN_PT, labelspacing=0.5, handletextpad=0.3)
fig.supxlabel("Realised ρ² of the test models (fold)", fontsize=8.5)
fig.supylabel("Source-only diagnostic ρ²", fontsize=8.5)
fig.savefig(out)
common.write_provenance(out, data_dir, ["diagnostic_folds_nondegenerate.csv"],
    subset=f"{len(df)} folds of 7 benchmarks (folds per panel in the titles), non-degenerate test models only (true accuracy 5-95%), regression on source solve rate",
    script="src/figA1_diagnostic.py",
    note="Folds are not independent (a test model is in the sources of the other folds of its regime). No statistic computed here; the within-benchmark statistics are experiment-repo's mechanism_k2_org_bootstrap.csv.")
