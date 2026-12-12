"""Fig. 2 (C2a, C2b): (a) floor gap on PPI's benchmarks, no coverage claim; (b) paired width ratio vs shipped PPI++ of the
feasible estimator against n over the whole (n, N) grid of each dataset, hollow where a width claim is not established,
headline cells ringed. Reads experiment-repo's e2_audit.csv and e3_cell_summary.csv + e3_cells.csv."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from common import *

LEARNERS = ["quad", "spline", "iso", "add", "gbm"]  # DESIGN section 2: primary comparison pool_L vs ppipp


def check_against_verdict(B, V):
    """The ratios drawn must be the ones experiment-repo's C2b verdict file states (headline cell, layer z, pool_<learner>)."""
    import numpy as np
    V = V[V.learner != "ALL(declared)"]
    S = B[B.headline & (B.layer == "z") & B.method.str.startswith("pool_") & (B.learner != "affine")]
    m = V.merge(S, on=["dataset", "n", "N", "learner"], how="outer", indicator=True, validate="one_to_one")
    if (m._merge != "both").any():
        sys.exit("e3_verdict_c2b.csv and e3_cell_summary.csv list different headline rows: " + str(m[m._merge != "both"][["dataset", "learner"]].values.tolist()))
    if not (np.allclose(m.ratio, m.width_ratio_vs_ppipp, rtol=0, atol=1e-9) and np.allclose(m.ci99_lo, m.ratio_ci99_lo, rtol=0, atol=1e-9)
            and (m.valid_x == m.valid_y).all() and (m.valid_ppipp_x == m.valid_ppipp_y).all()):
        sys.exit("e3_verdict_c2b.csv disagrees with e3_cell_summary.csv on the headline ratios or validity flags")


PRIMARY = "spline"                      # the learner drawn in (b); the caption gives the extremes over all declared learners
DECLARED = ["quad", "spline", "iso", "add"]
RKEY = [1.0, 3.0, 10.0, 30.0]           # N/n of the grid
RCOL = [OI["sky"], OI["blue"], OI["orange"], OI["verm"]]
YLIM = (0.945, 1.075)
FIG_H = 4.6                             # page budget: at most about 4.6 in at 5.5 in width (paper-repo request, figtab-repo#4)


def grid_rows(B, learner):
    G = B[(B.layer == "z") & (B.method == f"pool_{learner}")].copy()
    G["r"] = G.N / G.n
    if not set(G.r).issubset(RKEY):
        sys.exit(f"N/n values {sorted(set(G.r))} are not in the grid {RKEY} the colours are defined for")
    return G


def write_caption(out, A, B, names, low, worst, G, D):
    """Caption suggestion with every count taken from the rows drawn (describe-from-code: definitions are those of
    experiment-repo's src/realsim.py: pool_<L> = cross-fitted (K=5) learner, lambda = N/(n+N), layer z)."""
    nA = len(names)
    H = G[G.headline]
    ok = G[G.width_claim_ok.astype(bool)]
    off = G[G.width_ratio_vs_ppipp > YLIM[1]]
    inband = ((ok.ratio_ci99_lo >= EQUIV[0]) & (ok.ratio_ci99_hi <= EQUIV[1])).sum()
    reps = "/".join(str(int(x)) for x in sorted(set(G.R)))
    n0 = "; ".join(f"{d} {int(g[g.width_claim_ok.astype(bool)].n.min())}" for d, g in G.groupby("dataset") if g.width_claim_ok.any())
    none = ", ".join(d for d in names if d in set(G.dataset) and not G[G.dataset == d].width_claim_ok.any())
    okD = D[D.width_claim_ok.astype(bool)]
    lo, hi = okD.loc[okD.width_ratio_vs_ppipp.idxmin()], okD.loc[okD.width_ratio_vs_ppipp.idxmax()]
    lo_free = max(0.0, 1 - lo.width_ratio_vs_ppipp_free)   # gain left against unclipped PPI++ (the miscalibration part), in width fraction
    cell = lambda r: f"{r.dataset}, $n$={int(r.n)}, $N$={int(r.N)}, {r.learner}"
    cap = (f"Floor and feasible gain on PPI's benchmark datasets. (a) Efficient width $\\div$ PPI++ width in the $N\\to\\infty$ limit with known $g$ "
           f"($1/\\sqrt{{1+V_r/\\sigma^2}}$; asymptotic, no coverage claim) for {nA} datasets: per dataset the low-capacity learner with the largest "
           f"$V_r/\\sigma^2$ with its 95\\% row-bootstrap interval, the other learners as dots; the dashed line is the threshold 0.985. "
           f"{(worst.ratio.loc[names] >= FLOOR_R).sum()} of {nA} datasets have their largest-$V_r$ learner at or above 0.985. "
           f"(b) Finite-sample paired width ratio against $n$ over the whole $(n,N)$ grid of each dataset ({len(G)} cells with $N/n\\in\\{{{','.join(str(int(x)) for x in sorted(set(G.r)))}\\}}$, colour and marker), "
           f"pooled recalibrated estimator with the {PRIMARY} learner (cross-fitted, $K=5$, $\\lambda=N/(n+N)$) over shipped PPI++ (\\texttt{{ppi\\_py}}, $\\hat\\lambda$ clipped to $[0,1]$), "
           f"Wald $z$ interval, {reps} repetitions per cell; vertical bars: 99\\% interval of the paired ratio; the shaded band is 0.97--1.03. "
           f"Filled: the lower 95\\% Wilson bound of both the method's and PPI++'s coverage is at least 94\\% (a width claim; {len(ok)} of {len(G)} cells); "
           f"hollow: it is not (unresolved, not shown to under-cover). Rings: the headline cell of the dataset, the judged cell; the other cells are descriptive. "
           f"Dashes: the same ratio against unclipped PPI++ (post hoc), so the clip part is the distance between marker and dash. "
           f"Triangles at the top edge: ratio above {YLIM[1]} ({len(off)} cells, all hollow: {'yes' if not off.width_claim_ok.astype(bool).any() else 'NO -- CHECK'}; largest {off.width_ratio_vs_ppipp.max():.1f}). "
           f"Smallest $n$ with a width claim: {n0}; none for {none}. "
           f"Of the {len(ok)} filled cells, {inband} have their whole interval inside the band; their ratios lie between {ok.width_ratio_vs_ppipp.min():.3f} and {ok.width_ratio_vs_ppipp.max():.3f}. "
           f"Over all {len(okD)} filled cells of the {len(DECLARED)} declared learners ({', '.join(DECLARED)}) the smallest ratio is {lo.width_ratio_vs_ppipp:.3f} ({cell(lo)}; "
           f"against unclipped PPI++ {lo.width_ratio_vs_ppipp_free:.3f}, so {100 * (1 - lo.width_ratio_vs_ppipp) - 100 * lo_free:.1f} of its {100 * (1 - lo.width_ratio_vs_ppipp):.1f} points of width gain are the clip part and {100 * lo_free:.1f} remain) "
           f"and the largest {hi.width_ratio_vs_ppipp:.3f} ({cell(hi)}). "
           f"At the {len(H)} headline cells the ratios lie between {H.width_ratio_vs_ppipp.min():.3f} and {H.width_ratio_vs_ppipp.max():.3f} "
           f"({H.width_claim_ok.astype(bool).sum()} filled).")
    cap = cap.replace("\\\\", "\\")
    open(os.path.join(out, "fig2_caption.txt"), "w").write(cap + "\n")


def main():
    a = args(__doc__)
    style()
    A = e2_native(a.results)
    Ball = e3_native(a.results)
    check_against_verdict(Ball, read(a.results, "e3_verdict_c2b.csv", ["dataset", "n", "N", "learner", "ratio", "ci99_lo", "ci99_hi", "valid", "valid_ppipp"]))
    G = grid_rows(Ball, PRIMARY)
    D = pd.concat([grid_rows(Ball, l).assign(learner=l) for l in DECLARED])
    names = list(dict.fromkeys(A.dataset))
    gnames = [d for d in names if d in set(G.dataset)]
    gnames += [d for d in dict.fromkeys(G.dataset) if d not in gnames]
    fig = plt.figure(figsize=(FULL_W, FIG_H))
    top = fig.add_gridspec(1, 1, left=0.31, right=0.985, top=0.945, bottom=0.70)
    bot = fig.add_gridspec(2, 4, left=0.085, right=0.985, top=0.575, bottom=0.08, hspace=0.42, wspace=0.12)
    ax1 = fig.add_subplot(top[0])
    ax1.axvline(1, color="0.5", lw=0.6, zorder=1)
    ax1.axvline(FLOOR_R, color="0.25", lw=0.7, ls=(0, (3, 2)), zorder=1)  # C2a threshold R = 0.985
    # (a): per dataset, the low-capacity learner with the largest V_r/sigma^2 (the C2a decision rows) with its 95% CI;
    # the other learners as small grey points (hgb, the high-capacity check, as open grey squares), no bars
    low = A[A.learner != "hgb"]
    worst = low.loc[low.groupby("dataset").Vr_over_sigma2.idxmax()].set_index("dataset")
    for i, n in enumerate(names):
        o = A[(A.dataset == n) & (A.learner != worst.learner[n])]
        ax1.plot(o.ratio, [i] * len(o), "o", ms=2.0, mfc="0.6", mec="none", zorder=2)
        h = o[o.learner == "hgb"]
        ax1.plot(h.ratio, [i] * len(h), "s", ms=3.0, mfc="white", mec="0.35", mew=0.6, zorder=2)
    w = worst.loc[names]
    ax1.errorbar(w.ratio, range(len(names)), xerr=[w.ratio - w.ratio_lo, w.ratio_hi - w.ratio], fmt="o", ms=3.4, lw=0.8,
                 capsize=1.2, color=OI["blue"], zorder=3)
    ax1.set_yticks(range(len(names)), [f"{n} ({worst.learner[n]})" for n in names])
    ax1.set_ylim(len(names) - 0.4, -0.6)
    ax1.set_title(r"(a) floor gap: efficient width ÷ PPI++ width, $N\to\infty$, known $g$; dashed 0.985", loc="left")
    ax1.legend(handles=[Line2D([], [], marker="o", ls="-", ms=3.4, lw=0.8, color=OI["blue"], label="largest $V_r/\\sigma^2$ (95% CI)"),
                        Line2D([], [], marker="o", ls="", ms=2.0, color="0.6", label="other low-capacity learners"),
                        Line2D([], [], marker="s", ls="", ms=3.0, mfc="white", mec="0.35", mew=0.6, label="hgb (high capacity)")],
               loc="lower left", handletextpad=0.3, borderaxespad=0.2, labelspacing=0.25, frameon=True, facecolor="white",
               edgecolor="none", framealpha=1.0).set_zorder(5)
    ax1.set_xlim(min(0.98, A.ratio_lo.min() - 0.002), 1.003)

    # (b): one small panel per dataset, paired ratio vs the shipped PPI++ against n (log), every (n, N) cell of the grid,
    # z layer, pooled estimator with the primary learner; colour/marker = N/n, hollow = no width claim, ring = headline cell,
    # dash = ratio vs the unclipped PPI++ (post hoc, RC1), triangle at the top edge = off the plotted range
    ymax = YLIM[1]
    for k, d in enumerate(gnames):
        ax = fig.add_subplot(bot[k // 4, k % 4])
        ax.axhspan(*EQUIV, color="0.92", lw=0, zorder=0)
        ax.axhline(1, color="0.5", lw=0.6, zorder=1)
        g = G[G.dataset == d]
        for _, r in g.iterrows():
            j = RKEY.index(r.r)
            x = np.log10(r.n) + (j - 1.5) * 0.07
            ok = bool(r.width_claim_ok)
            col = RCOL[j]
            if r.width_ratio_vs_ppipp > ymax:
                ax.plot([x], [ymax - 0.006], marker="^", ms=3.4, ls="", color=col, mfc="white", mew=0.7, zorder=4, clip_on=False)
                continue
            ax.plot([x, x], [max(r.ratio_ci99_lo, YLIM[0]), min(r.ratio_ci99_hi, ymax)], color=col, lw=0.7, zorder=2)
            ax.plot([x], [r.width_ratio_vs_ppipp], marker=MARKERS[j], ms=3.2, ls="", color=col, mfc=col if ok else "white", mew=0.7, zorder=3)
            if r.width_ratio_vs_ppipp_free == r.width_ratio_vs_ppipp_free and YLIM[0] < r.width_ratio_vs_ppipp_free < ymax:
                ax.plot([x], [r.width_ratio_vs_ppipp_free], marker="_", ms=5.5, mew=0.8, color=col, ls="", zorder=3)
            if r.headline:
                ax.plot([x], [r.width_ratio_vs_ppipp], marker="o", ms=7, ls="", mfc="none", mec="black", mew=0.7, zorder=4)
        ax.set_xticks(np.log10([50, 100, 300, 1000]), ["50", "100", "300", "1000"])
        ax.set_xlim(np.log10(50) - 0.2, np.log10(1000) + 0.2)
        ax.set_ylim(*YLIM)
        ax.set_title(d.replace("_", " "), loc="left", fontsize=TICK_PT + 0.5, pad=4)
        if k % 4:
            ax.tick_params(labelleft=False)
        else:
            ax.set_ylabel("width ÷ PPI++")
        if k // 4 == 1 or k + 4 >= len(gnames):
            ax.set_xlabel("$n$")
    ax1b = fig.add_subplot(bot[1, 3])
    ax1b.axis("off")
    hs = [Line2D([], [], marker=MARKERS[j], ls="", ms=3.2, color=RCOL[j], label=f"$N/n$ = {int(RKEY[j])}") for j in range(len(RKEY))]
    hs += [Line2D([], [], marker="o", ls="", ms=3.2, color="0.3", label="filled: claim"),
           Line2D([], [], marker="o", ls="", ms=3.2, mfc="white", color="0.3", label="hollow: no claim"),
           Line2D([], [], marker="o", ls="", ms=7, mfc="none", mec="black", mew=0.7, label="headline cell"),
           Line2D([], [], marker="_", ls="", ms=5.5, mew=0.8, color="0.3", label="unclipped PPI++"),
           Line2D([], [], marker="^", ls="", ms=3.4, mfc="white", color="0.3", label=f"above {ymax}")]
    ax1b.legend(handles=hs, loc="center left", handletextpad=0.2, labelspacing=0.2, borderaxespad=0, bbox_to_anchor=(-0.02, 0.5),
                title=f"learner: {PRIMARY}", title_fontsize=TICK_PT, alignment="left")
    fig.text(0.01, 0.625, "(b) feasible estimator against $n$, every $(n,N)$ cell; band 0.97–1.03", fontsize=LABEL_PT, ha="left")
    save(fig, a.out, "fig2_benchmark_null.pdf")
    write_caption(a.out, A, Ball, names, low, worst, G, D)


if __name__ == "__main__":
    main()
