"""Appendix figure (C5, a negative result): the labeled-only diagnostic of V_r/sigma^2 and the safeguarded estimator S1 with the
selection inside the repetition loop.  Reads experiment-repo's e6_diag.csv, e6_rules.csv, e6_paired_coverage.csv, e6_verdict.csv
and e4_spectrum.csv (for the primary cell of each predictor).
(a) at the primary cell of each of the 60 constructed predictors: mean over repetitions of the cross-validated estimate rho_hat
against the pool value V_r/sigma^2 (spline learner), bars 95% over the Monte Carlo error of the mean; the band is the tolerance
of the verdict, |rho_hat - rho| <= 0.03 + 0.1|rho|; filled = inside.  (b) rho_hat - rho in every (predictor, cell) by n.
(c) S1 (primary rule) paired width ratio to shipped PPI++ and (d) paired difference of coverage (selected minus shipped PPI++, the
same repetitions) in the 71 cells where shipped PPI++ has valid coverage; same order in (c), (d): by the ratio.
Share within tolerance and Spearman correlation of (a) and the counts of (c), (d) are recomputed here and must equal e6_verdict.csv."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy import stats
from common import *

POOL_FAMILY = {"acs": ("o", OI["blue"], "ACS income"), "cal": ("s", OI["verm"], "California housing"), "wine": ("^", OI["green"], "wine")}
NMARK = {100: ("v", "n=100"), 300: ("s", "n=300"), 1000: ("o", "n=1000")}
SYMLOG = 0.03


def tol_ok(rho, rho_hat):
    return (rho_hat - rho).abs() <= 0.03 + 0.1 * rho.abs()


def stat(V, key):
    v = V[V.statistic == key]
    if len(v) != 1:
        sys.exit(f"e6_verdict.csv has no single row `{key}`")
    return v.iloc[0]


def main():
    a = args(__doc__)
    style()
    D = read(a.results, "e6_diag.csv", ["name", "pool", "n", "N", "rho_pool", "rho_hat_mean", "rho_hat_mc_se"])
    S = read(a.results, "e6_rules.csv", ["name", "n", "N", "rule", "fallback", "coverage", "cov_lo", "valid_sel", "valid_fallback",
                                        "ratio_vs_fallback", "ci99_lo", "ci99_hi"])
    P = read(a.results, "e6_paired_coverage.csv", ["name", "n", "N", "fallback", "diff", "ci999_lo", "ci999_hi", "below_zero_999"])
    V = read(a.results, "e6_verdict.csv", ["statistic", "value"])
    E = read(a.results, "e4_spectrum.csv", ["name", "n", "N", "primary"])
    prim = E[E.primary == 1][["name", "n", "N"]].drop_duplicates()
    dp = D.merge(prim, on=["name", "n", "N"])
    ok = tol_ok(dp.rho_pool, dp.rho_hat_mean)
    sp = stats.spearmanr(dp.rho_hat_mean, dp.rho_pool)[0]
    for key, val in (("a_n_predictors_primary_cell", len(dp)), ("a_share_within_tolerance", ok.mean()), ("a_spearman_rho_hat_vs_pool", sp)):
        if abs(float(stat(V, key).value) - val) > 1e-9:
            sys.exit(f"e6_verdict.csv `{key}` = {stat(V, key).value} differs from the value recomputed here ({val})")
    s = S[(S.rule == "S1") & (S.fallback == "ppipp") & (S.valid_fallback == 1)].merge(
        P[P.fallback == "ppipp"], on=["name", "n", "N"], how="left", validate="one_to_one")
    if s["diff"].isna().any():
        sys.exit("e6_paired_coverage.csv has no row for some S1 cells with valid fallback")
    n_inv = int((s.valid_sel == 0).sum())
    n_big = int(((s.n >= 300) & (s.ci99_hi > 1.02)).sum())
    if int(stat(V, "ppipp: c_cells_selected_invalid_coverage (all n)").value) != n_inv or \
            int(stat(V, "ppipp: b_cells_with_upper99_ratio>1.02 (n>=300)").value) != n_big or \
            int(stat(V, "ppipp: S1 cells with valid fallback (all n)").value) != len(s):
        sys.exit("cell counts of e6_verdict.csv differ from those recomputed from e6_rules.csv")
    s = s.sort_values("ratio_vs_fallback").reset_index(drop=True)

    fig = plt.figure(figsize=(FULL_W, 6.3))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.35, 1, 1], hspace=0.38, wspace=0.34, left=0.095, right=0.985, top=0.965, bottom=0.115)
    axa, axb = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    axc, axd = fig.add_subplot(gs[1, :]), fig.add_subplot(gs[2, :])

    # (a)
    lim = (-0.7, 6)
    xs = np.linspace(-0.2, 5, 400)
    for ax in (axa,):
        ax.set_xscale("symlog", linthresh=SYMLOG), ax.set_yscale("symlog", linthresh=0.1)
    axa.fill_between(xs, xs - (0.03 + 0.1 * np.abs(xs)), xs + (0.03 + 0.1 * np.abs(xs)), color="0.9", lw=0, zorder=0)
    axa.plot(xs, xs, color="0.5", lw=0.6, zorder=1)
    for fam, (mk, col, _) in POOL_FAMILY.items():
        g = dp[dp.pool.str.startswith(fam)]
        o = tol_ok(g.rho_pool, g.rho_hat_mean)
        for sel, fill in ((o, True), (~o, False)):
            h = g[sel]
            axa.errorbar(h.rho_pool, h.rho_hat_mean, yerr=1.96 * h.rho_hat_mc_se, fmt=mk, ms=3.4, color=col,
                         mfc=col if fill else "white", mew=0.7, elinewidth=0.5, capsize=0, zorder=3)
    axa.set_xlim(-0.01, 5), axa.set_ylim(-0.8, 6.5)
    axa.set_xlabel("pool $V_r/\\sigma^2$ (spline)"), axa.set_ylabel("CV estimate $\\hat\\rho$, mean over repetitions")
    axa.set_title("(a) diagnostic at the primary cells", loc="left", fontsize=LABEL_PT)
    ticks = [0, 0.03, 0.1, 0.3, 1, 3]
    axa.set_xticks(ticks, ["0", "0.03", "0.1", "0.3", "1", "3"])
    axa.set_yticks([-0.3, 0, 0.1, 1, 3], ["$-$0.3", "0", "0.1", "1", "3"])
    axa.text(0.04, 0.96, f"{int(ok.sum())} of {len(dp)} inside\nSpearman {sp:.2f}", transform=axa.transAxes, va="top", fontsize=TICK_PT)

    # (b)
    rng = np.random.default_rng(0)
    b = D.rho_hat_mean - D.rho_pool
    axb.set_yscale("symlog", linthresh=SYMLOG), axb.set_xscale("log")
    for n_, (mk, lab) in NMARK.items():
        m = D.n == n_
        axb.plot(n_ * np.exp(rng.uniform(-0.12, 0.12, int(m.sum()))), b[m], mk, ms=2.6, mfc="none", mec="0.35", mew=0.5, zorder=2)
        axb.plot([n_ * 0.78, n_ * 1.28], [b[m].median()] * 2, color=OI["verm"], lw=1.4, zorder=3)
    axb.axhline(0, color="0.5", lw=0.6, zorder=1)
    axb.set_xticks(list(NMARK), [str(k) for k in NMARK]), axb.set_xlim(70, 1450)
    axb.tick_params(which="minor", length=0, labelbottom=False)
    axb.set_yticks([-0.3, -0.1, 0, 0.1, 0.3, 1, 3], ["$-$0.3", "$-$0.1", "0", "0.1", "0.3", "1", "3"])
    axb.set_xlabel("labeled rows $n$"), axb.set_ylabel("$\\hat\\rho$ mean $-$ pool $V_r/\\sigma^2$")
    axb.set_title("(b) bias of the diagnostic, all cells", loc="left", fontsize=LABEL_PT)

    # (c), (d)
    x = np.arange(len(s))
    colr = np.where(s.valid_sel == 1, OI["blue"], OI["verm"])
    for n_, (mk, _) in NMARK.items():
        m = (s.n == n_).values
        for ax, y, lo, hi in ((axc, s.ratio_vs_fallback, s.ci99_lo, s.ci99_hi), (axd, 100 * s["diff"], 100 * s.ci999_lo, 100 * s.ci999_hi)):
            ax.errorbar(x[m], y[m], yerr=[(y - lo)[m], (hi - y)[m]], fmt="none", ecolor="0.6", elinewidth=0.5, zorder=2)
            for c_ in (OI["blue"], OI["verm"]):
                mm = m & (colr == c_)
                ax.plot(x[mm], y[mm], mk, ms=3.6, color=c_, mfc=c_, mew=0.4, zorder=3)
    YT = 1.4
    axc.axhspan(*EQUIV, color="0.92", lw=0, zorder=0)
    axc.axhline(1.02, color="0.4", lw=0.6, ls=(0, (3, 2)), zorder=1)
    axc.axhline(1, color="0.5", lw=0.5, zorder=1)
    axc.set_ylim(0.8, YT)
    axc.set_yticks([0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4])
    axc.text(0.005, 1.02, "1.02", transform=axc.get_yaxis_transform(), va="bottom", fontsize=TICK_PT, color="0.3")
    off = s[s.ratio_vs_fallback > YT]
    if len(off):
        axc.text(off.index.min() - 1.5, YT, "off scale:\n" + ", ".join(f"{v:.1f}" for v in off.ratio_vs_fallback) + " $\\rightarrow$", ha="right", va="top",
                 fontsize=TICK_PT, color="0.2", linespacing=0.95)
    axc.set_ylabel("S1 width ratio\nto shipped PPI++")
    axc.set_title("(c) width of the safeguarded estimator S1, cells with valid shipped-PPI++ coverage", loc="left", fontsize=LABEL_PT)
    axd.axhline(0, color="0.4", lw=0.6, zorder=1)
    axd.set_ylabel("coverage, S1 $-$ PPI++\n(points of 100)")
    axd.set_title("(d) coverage change of S1 against shipped PPI++, same repetitions", loc="left", fontsize=LABEL_PT)
    for ax in (axc, axd):
        ax.set_xlim(-1, len(s))
        ax.set_xticks([])
    axd.set_xlabel(f"the {len(s)} cells ordered by the S1 width ratio of (c)")
    h = [Line2D([], [], marker=mk, ls="", color="0.3", ms=3.6, label=lab) for _, (mk, lab) in NMARK.items()]
    h += [Line2D([], [], marker="o", ls="", color=OI["blue"], ms=3.6, label="S1 coverage valid"),
          Line2D([], [], marker="o", ls="", color=OI["verm"], ms=3.6, label="S1 coverage not valid")]
    axd.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=5, handletextpad=0.2, columnspacing=1.0, borderaxespad=0)
    ha = [Line2D([], [], marker=mk, ls="", color=col, ms=3.6, label=lab) for mk, col, lab in POOL_FAMILY.values()]
    ha += [Line2D([], [], marker="o", ls="", mfc="white", color="0.3", ms=3.6, label="hollow: outside the tolerance")]
    fig.legend(handles=ha, loc="lower center", ncol=4, handletextpad=0.2, columnspacing=1.0, bbox_to_anchor=(0.5, 0.0), borderaxespad=0.2)
    save(fig, a.out, "figa_c5_negative.pdf")
    write_caption(a.out, D, dp, ok, sp, s, n_inv, n_big, b, V)


def write_caption(out, D, dp, ok, sp, s, n_inv, n_big, b, V):
    lo, hi = float(stat(V, "a_spearman_rho_hat_vs_pool").lo), float(stat(V, "a_spearman_rho_hat_vs_pool").hi)
    med = {n_: float(b[D.n == n_].median()) for n_ in NMARK}
    sg = lambda v: f"{v:+.2f}".replace("-", "$-$")
    off = s[s.ratio_vs_fallback > 1.4]
    real = s[s.below_zero_999 == 1]
    inv = s[s.valid_sel == 0]
    big = s[(s.n >= 300) & (s.ci99_hi > 1.02)]
    cap = ("The labeled-only diagnostic and the safeguarded estimator (claim C5; not borne out). "
           f"(a) At the primary cell of each of {len(dp)} constructed predictors, the mean over repetitions of the cross-validated estimate $\\hat\\rho$ of $V_r/\\sigma^2$ (spline learner) "
           "against the value computed on the whole pool; bars are 95\\% intervals for the mean over the repetitions; the grey band is the verdict's tolerance, "
           "$|\\hat\\rho-\\rho|\\le 0.03+0.1|\\rho|$. "
           f"{int(ok.sum())} of {len(dp)} predictors are inside; Spearman correlation {sp:.2f} (bootstrap 95\\% interval {lo:.2f} to {hi:.2f}). "
           "(b) $\\hat\\rho$ minus the pool value for every predictor and cell, by $n$; the red bar is the median "
           f"({sg(med[100])} at $n=100$, {sg(med[300])} at $n=300$, {sg(med[1000])} at $n=1000$). "
           "(c) and (d): the safeguarded estimator S1, which switches to the pooled spline interval if $\\hat\\rho-1.645\\,\\widehat{\\mathrm{se}}>0$ in that repetition, otherwise keeps shipped PPI++; the selection is made inside every repetition. "
           f"Cells are the {len(s)} (predictor, $n$, $N$) cells where shipped PPI++ has valid coverage (lower 95\\% Wilson bound $\\ge 94\\%$). "
           "(c) Mean over repetitions of the paired width ratio S1 over shipped PPI++ with its 99\\% interval; the dashed line is 1.02, the shaded band the equivalence band [0.97, 1.03]. "
           f"{n_big} cells with $n\\ge 300$ have the upper end above 1.02"
           + (f"; {len(off)} cells with $n={'/'.join(str(int(v)) for v in sorted(set(off.n)))}$ have ratios {', '.join(f'{v:.1f}' for v in off.ratio_vs_fallback)}, off the scale. " if len(off) else ". ") +
           "(d) Coverage of S1 minus coverage of shipped PPI++ on the same repetitions, with a 99.9\\% interval. "
           f"S1 coverage is not valid in {n_inv} cells (red): in {int((real.valid_sel == 0).sum())} of them the interval of the difference lies below zero, "
           f"in the other {int(((inv.below_zero_999 == 0)).sum())} it contains zero; "
           f"{int(((s.valid_sel == 1) & (s.below_zero_999 == 1)).sum())} cells with valid S1 coverage have the interval below zero.")
    open(os.path.join(out, "figa_c5_negative_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
