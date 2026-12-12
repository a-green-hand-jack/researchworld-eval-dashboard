"""Fig. 4 (C4, appendix): crossover sample size n* of the recalibrated estimator against PPI++ in paired MSE, measured vs
the closed form (no fitted constant). Reads experiment-repo's E5 files:
  e5_nstar.csv: one row per (estimator in {crossfit, insample}, a = V_r/sigma^2, d = q, r = N/n): nstar_measured with its 95%
      interval ci_lo/ci_hi (isotonic fit of the paired MSE ratio, parametric interval over the Monte Carlo SE), censored flag,
      nstar_formula, primary (1 = the confirmatory set fixed before the run: predicted n* in [10q, 500]), status;
  e5_curve_check.csv: measured paired MSE ratio against n with its MC SE beside the closed-form ratio, per the same cell.
(a) measured vs closed-form n*, log-log, identity and the factor-2 band [n*/2, 2n*] of the pinned rule; every row of e5_nstar.csv
    is drawn (confirmatory filled, descriptive hollow); rows whose closed form is below 1 (no crossing predicted) sit in the
    strip left of the dotted line at their measured n*, censored ones (ratio already below 1 at the smallest n of the grid) as
    a downward arrow at that n.
(b) two example cells of the cross-fitted estimator at N/n = 10: the paired MSE ratio against n with the closed form, one
    where the formula holds and one where it fails; markers on the bottom strip as the old figure.
The script stops if the counts of the status column disagree with the factor-2 rule recomputed from the plotted rows."""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullFormatter, ScalarFormatter
from common import *

AVALS = [0.03, 0.05, 0.1, 0.3, 1.0]
ACOL = [OI["sky"], OI["blue"], OI["green"], OI["orange"], OI["verm"]]
EXAMPLES = [("crossfit", 0.05, 5, 10, "formula holds"), ("crossfit", 0.3, 2, 10, "formula fails")]
XSTRIP = 0.45   # x position of the strip of rows with closed-form n* < 1
LO, HI = 0.5, 2.0   # the pinned factor-2 rule: measured in [pred/2, 2 pred]


def check_status(N):
    """status and primary of e5_nstar.csv must agree with the factor-2 rule recomputed from the drawn numbers."""
    m = N.nstar_measured.notna() & (N.nstar_formula > 0)
    q = N.nstar_measured / N.nstar_formula
    inb = m & (q >= LO) & (q <= HI)
    conf = N.status == "confirmed"
    if (inb != conf).any():
        sys.exit("e5_nstar.csv: status 'confirmed' disagrees with measured/formula in [0.5, 2] for rows "
                 + str(N[inb != conf][["estimator", "a", "d", "r", "status"]].values.tolist()))
    P = N[N.primary == 1]
    if not (P.status == "confirmed").all():
        sys.exit("e5_nstar.csv: a confirmatory row is not confirmed")


def wilson_rows(P, W):
    """e5_nstar_wilson.csv counts (confirmed/total at three levels of the confirmatory set) must equal those recomputed from e5_nstar.csv."""
    got = [(len(P), (P.status == "confirmed").sum()),
           (len(P.drop_duplicates(["a", "d", "r"])), len(P[P.status == "confirmed"].drop_duplicates(["a", "d", "r"]))),
           (len(P.drop_duplicates(["a", "d"])), len(P[P.status == "confirmed"].drop_duplicates(["a", "d"])))]
    if len(W) != 3 or any((int(w.total), int(w.confirmed)) != g for (_, w), g in zip(W.iterrows(), got)):
        sys.exit("e5_nstar_wilson.csv disagrees with the counts recomputed from e5_nstar.csv: " + str(got))
    if (W.confirmed != W.total).any():
        sys.exit("some confirmatory unit is not confirmed at a coarser level; the caption sentence 'all are confirmed' must be rewritten")
    return W


def write_caption(out, N, C, ex, W):
    P, D = N[N.primary == 1], N[N.primary == 0]
    W = wilson_rows(P, W)
    wl = [float(x) for x in W.wilson95_lo]
    q = lambda d: d.nstar_measured / d.nstar_formula
    cens = N[N.censored != "no"]
    strip = N[(N.nstar_formula < 1) & (N.censored == "no")]
    nm = lambda d: f"{len(d)}"
    cap = (f"Crossover sample size of the recalibrated estimator against shipped PPI++ in paired MSE, measured against the "
           f"first-order closed form (E5; no fitted constant). (a) Measured $n^*$ (isotonic fit of the paired MSE ratio over $n$; vertical bars: 95\\% "
           f"interval over the Monte Carlo SE) against the closed-form $n^*$, log--log; the line is the identity, the band is the pinned rule "
           f"$[n^*/2,\\,2n^*]$. Colour: $V_r/\\sigma^2$; circles: cross-fitted ($K=5$), squares: in-sample estimator; $q=d\\in\\{{{','.join(str(int(x)) for x in sorted(set(N.d)))}\\}}$, "
           f"$N/n\\in\\{{{','.join(str(int(x)) for x in sorted(set(N.r)))}\\}}$. Filled: the {nm(P)} confirmatory rows (closed-form $n^*\\in[10q,500]$, fixed before the run), "
           f"{(P.status == 'confirmed').sum()} of them inside the band, measured/closed form between {q(P).min():.2f} and {q(P).max():.2f} (median {q(P).median():.2f}). "
           f"The {int(W.total.iloc[0])} rows are {int(W.total.iloc[1])} distinct cells of $(V_r/\\sigma^2, q, N/n)$ in {int(W.total.iloc[2])} settings $(V_r/\\sigma^2, q)$; all are confirmed at each level, "
           f"with lower 95\\% Wilson bounds {wl[0]:.2f}, {wl[1]:.2f} and {wl[2]:.2f} for rows, cells and settings (treated as independent draws, which they are not where they share a cell: the setting bound is the conservative one). "
           f"Hollow: the {nm(D)} descriptive rows (closed form $<10q$ or beyond the grid; they are not dropped), of which {(D.status == 'confirmed').sum()} lie inside the band and "
           f"{(D.status == 'failed').sum()} fail the rule (measured $n^*$ far above the formula; {(D[D.status == 'failed'].a >= 0.3).sum()} of them at $V_r/\\sigma^2\\geq0.3$). "
           f"Left of the dotted line: {len(strip) + len(cens)} rows with closed-form $n^*<1$ (no crossing predicted), at their measured $n^*$; "
           f"{len(cens)} of them censored (the ratio is already below 1 at the smallest $n$ of the grid, drawn as arrows at that $n$). "
           f"(b, c) Paired MSE ratio against $n$ for two cells of the cross-fitted estimator at $N/n=10$: "
           + "; ".join(f"{lab}: $V_r/\\sigma^2={a:g}$, $q={d}$" for _, a, d, _, lab in ex)
           + "; points: measured with 95\\% Monte Carlo interval, line: closed form; triangles on the bottom strip: closed-form (open) and measured (filled) $n^*$ (cut at the top edge at 1.5); an open left-pointing triangle means the closed-form $n^*$ lies left of the plotted range (its value is printed in the panel).")
    open(os.path.join(out, "fig4_caption.txt"), "w").write(cap.replace("\\\\", "\\") + "\n")


def main():
    a = args(__doc__)
    style()
    N = read(a.results, "e5_nstar.csv", ["estimator", "a", "d", "r", "nstar_measured", "ci_lo", "ci_hi", "censored",
                                         "nstar_formula", "primary", "status"])
    W = read(a.results, "e5_nstar_wilson.csv", ["level", "confirmed", "total", "wilson95_lo", "wilson95_hi"])
    C = read(a.results, "e5_curve_check.csv", ["estimator", "a", "d", "r", "n", "ratio_meas", "ratio_se", "ratio_pred"])
    if not set(N.a).issubset(AVALS):
        sys.exit(f"V_r/sigma^2 values {sorted(set(N.a))} are not in {AVALS}, the colours are defined for these")
    check_status(N)
    fig = plt.figure(figsize=(FULL_W, 3.45))
    gs = fig.add_gridspec(2, 2, left=0.075, right=0.985, top=0.935, bottom=0.255, wspace=0.28, hspace=0.42, width_ratios=[1.05, 1])
    ax = fig.add_subplot(gs[:, 0])
    xs = np.array([XSTRIP * 1.6, 600.0])
    g = np.geomspace(1, 600, 50)
    ax.fill_between(g, g * LO, g * HI, color="0.92", lw=0, zorder=0)
    ax.plot(g, g, color="0.5", lw=0.6, zorder=1)
    ax.axvline(0.72, color="0.5", lw=0.6, ls=":", zorder=1)
    nmin = C.groupby(["estimator", "a", "d", "r"]).n.min()
    for _, r in N.iterrows():
        col = ACOL[AVALS.index(r.a)]
        mk = "o" if r.estimator == "crossfit" else "s"
        prim = bool(r.primary)
        x = r.nstar_formula if r.nstar_formula >= 1 else XSTRIP
        if r.censored != "no":
            ax.plot([x], [nmin[(r.estimator, r.a, r.d, r.r)]], marker="v", ms=3.6, ls="", color=col, mfc="white", mew=0.7, zorder=3, clip_on=False)
            continue
        ax.plot([x, x], [r.ci_lo, r.ci_hi], color=col, lw=0.6, zorder=2)
        ax.plot([x], [r.nstar_measured], marker=mk, ms=3.0, ls="", color=col, mfc=col if prim else "white", mew=0.7, zorder=3)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.33, 600)
    ax.set_ylim(8, 600)
    ticks = [1, 3, 10, 30, 100, 300]
    ax.set_xticks([XSTRIP] + ticks, ["<1"] + [str(t) for t in ticks])
    ax.set_yticks([10, 30, 100, 300], ["10", "30", "100", "300"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("closed-form $n^*$")
    ax.set_ylabel("measured $n^*$")
    ax.set_title("(a) crossover $n^*$: measured vs closed form", loc="left", fontsize=LABEL_PT)
    ex = EXAMPLES
    axb = []
    for i, (est, av, d, r, lab) in enumerate(ex):
        b = fig.add_subplot(gs[i, 1])
        axb.append(b)
        c = C[(C.estimator == est) & np.isclose(C.a, av) & (C.d == d) & (C.r == r)].sort_values("n")
        n1 = N[(N.estimator == est) & np.isclose(N.a, av) & (N.d == d) & (N.r == r)]
        if c.empty or n1.empty:
            sys.exit(f"no E5 curve for the example cell {est}, a={av}, d={d}, r={r}")
        col = ACOL[AVALS.index(av)]
        b.axhline(1, color="0.5", lw=0.6, zorder=1)
        b.plot(c.n, c.ratio_pred, color="0.2", lw=0.9, zorder=2)
        b.errorbar(c.n, c.ratio_meas, yerr=1.96 * c.ratio_se, fmt="o", ms=2.6, lw=0.6, capsize=0.8, color=col, zorder=3)
        b.set_xscale("log")
        b.set_xlim(c.n.min() / 1.25, c.n.max() * 1.25)
        b.set_ylim(0.75, 1.5)
        tr = b.get_xaxis_transform()
        r0 = n1.iloc[0]
        xl = b.get_xlim()[0]
        if r0.nstar_formula >= xl:
            b.plot([r0.nstar_formula], [0.04], transform=tr, marker="^", ms=3.6, mfc="white", mec="0.2", mew=0.8, ls="", clip_on=False, zorder=4)
        else:   # closed form left of the plotted range: open left-pointing triangle at the edge, its value in the panel
            b.plot([xl], [0.04], transform=tr, marker="<", ms=3.6, mfc="white", mec="0.2", mew=0.8, ls="", clip_on=False, zorder=4)
            b.text(0.03, 0.62, f"closed form $n^*$ = {r0.nstar_formula:.1f}", transform=b.transAxes, fontsize=TICK_PT)
        if r0.censored == "no":
            b.plot([r0.ci_lo, r0.ci_hi], [0.04, 0.04], transform=tr, color=col, lw=0.8, zorder=4)
            b.plot([r0.nstar_measured], [0.04], transform=tr, marker="v", ms=3.6, color=col, ls="", clip_on=False, zorder=4)
        b.set_xticks([10, 30, 100, 300, 1000], ["10", "30", "100", "300", "1000"])
        b.xaxis.set_minor_formatter(NullFormatter())
        b.set_ylabel("MSE ÷ PPI++ MSE")
        b.set_title(f"({'bc'[i]}) $V_r/\\sigma^2$={av:g}, $q$={d}: {lab}", loc="left", fontsize=TICK_PT + 0.5, pad=3)
    axb[1].set_xlabel("labeled sample size $n$")
    h = [Line2D([], [], marker="o", ls="", ms=3.0, color=ACOL[i], label=f"$V_r/\\sigma^2$={AVALS[i]:g}") for i in range(len(AVALS))]
    h2 = [Line2D([], [], marker="o", ls="", ms=3.0, color="0.3", label="cross-fitted"),
          Line2D([], [], marker="s", ls="", ms=3.0, color="0.3", label="in-sample"),
          Line2D([], [], marker="o", ls="", ms=3.0, color="0.3", label="filled: confirmatory"),
          Line2D([], [], marker="o", ls="", ms=3.0, mfc="white", color="0.3", label="hollow: descriptive"),
          Line2D([], [], marker="v", ls="", ms=3.6, mfc="white", color="0.3", label="censored (ratio < 1 at the smallest $n$)")]
    fig.legend(handles=h + h2, loc="lower center", ncol=5, handletextpad=0.2, columnspacing=0.9, borderaxespad=0.1, labelspacing=0.3)
    save(fig, a.out, "fig4_crossover.pdf")
    write_caption(a.out, N, C, ex, W)


if __name__ == "__main__":
    main()
