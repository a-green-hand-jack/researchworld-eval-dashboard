"""(E2/E3, claim C2): observed gap against the gap predicted from the trace, K_eff law (a) and iid-Gaussian extreme value (b).
Source: results/predictors_real.csv (pools A, B; random and adaptive search) and results/predictors_synth.csv (random search), one point per
(pool, search procedure, n, K) cell; gap and the predictions are the analysis role's columns. Successive-halving cells are not drawn: their trace has no
complete K x n matrix, so every trace predictor equals the iid law there (results/MANIFEST.md). Cells with an observed gap <= 0 are drawn on the symmetric-log
part of the y axis (linear below 0.1 pt) so none is dropped; their number is written to <name>.facts.json."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

# (arm, pool or None, label, search procedures, filled?, colour index, marker index)
SERIES = [("synth", None, "synthetic pools (random)", ["random"], True, 5, 2),
          ("real", "A", "real pool A (random)", ["random"], True, 0, 0), ("real", "A", "real pool A (adaptive)", ["adaptive"], False, 0, 0),
          ("real", "B", "real pool B (random)", ["random"], True, 1, 1), ("real", "B", "real pool B (adaptive)", ["adaptive"], False, 1, 1)]
PANELS = [("pred_keff", "predicted gap, $K_{\\mathrm{eff}}$ law (points)"), ("pred_iid", "predicted gap, iid Gaussian (points)")]
LINTHRESH = 0.1   # points


def main():
    style.apply()
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.6), sharex=True, sharey=True, layout="constrained")
    frames, srcs, facts = [], [], {"linthresh_pts": LINTHRESH, "series": {}}
    for arm, pool, lab, procs, filled, ci, mi in SERIES:
        f = f"predictors_{arm}.csv"
        df = read(f)
        if pool is not None:
            df = df[df.pool == pool]
        df = df[df.search_proc.isin(procs)]
        if f not in srcs:
            srcs.append(f)
        c = style.COLORS[ci]
        for ax, (col, _) in zip(axs, PANELS):
            ax.scatter(pts(df[col]), pts(df.gap), s=8 if arm == "synth" else 12, marker=style.MARKERS[mi], facecolor=c if filled else "white",
                       edgecolor=c if arm == "real" else "white", alpha=0.7 if arm == "synth" else 0.95, lw=0.6 if arm == "real" else 0.2,
                       zorder=2 if arm == "synth" else 3, label=lab)
        facts["series"][lab] = {"cells": int(len(df)), "gap_le_0": int((df.gap <= 0).sum()), "min_gap_pts": float(pts(df.gap.min())),
                                "gap_below_linthresh": int((pts(df.gap) < LINTHRESH).sum())}
        frames.append(df[["src_row", "gap", "pred_keff", "pred_iid"]].assign(src_file=f, series=lab))
    allv = pd.concat(frames); v = pts(pd.concat([allv.pred_keff, allv.pred_iid, allv.gap])); v = v[v > 0]
    lo, hi = 10 ** np.floor(np.log10(LINTHRESH)), 10 ** np.ceil(np.log10(v.max()))
    for ax, (_, xl) in zip(axs, PANELS):
        ax.plot([LINTHRESH, hi], [LINTHRESH, hi], color="black", lw=0.7, zorder=1)
        ax.set_xscale("log"); ax.set_yscale("symlog", linthresh=LINTHRESH, linscale=0.5); ax.set_xlim(lo, hi); ax.set_ylim(-1.0, hi)
        ax.set_yticks([-1, 0, 0.1, 1, 10]); ax.set_yticklabels(["$-1$", "0", "0.1", "1", "10"]); ax.set_xticks([0.1, 1, 10]); ax.set_xticklabels(["0.1", "1", "10"])
        ax.axhline(LINTHRESH, color="0.6", lw=0.4, ls=":", zorder=1); ax.set_xlabel(xl)
    axs[0].set_ylabel("observed gap (points)")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=3, columnspacing=1.0, handletextpad=0.3, markerscale=1.1)
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)")
    save_figure(fig, "fig_E2_laws", pd.concat(frames), srcs)
    json.dump(facts, open(os.path.join(OUT_FIG, "fig_E2_laws.facts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
