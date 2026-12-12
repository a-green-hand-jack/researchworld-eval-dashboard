"""Fig. 3 (C3): measured paired width ratio of the pooled recalibrated estimator over shipped PPI++ against the ratio the
formula predicted before the run, one point per (constructed or benchmark predictor, learner) at the primary cell of its pool.
(a) the formula without the cost of learning g; (b) the formula with the first-order cost of learning (both predictions were
committed before any E4 interval was run).  Reads experiment-repo's e4_spectrum.csv and e4_verdict.csv.
Filled: valid coverage in both arms (a width claim); hollow: not (unresolved or invalid coverage), no width claim.
Points above the top of the axis are drawn as triangles on the top edge (their count is in the caption).
The Pearson r of logs printed in each panel is recomputed from the plotted rows and must equal e4_verdict.csv."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from common import *

LEARNERS = {"spline": ("o", OI["blue"]), "add": ("s", OI["verm"])}   # E4 has predictions for these two learners
PANELS = [("ratio_predicted_oracle", "pearson_r_log_oracle", "(a) formula, no learning cost"),
          ("ratio_predicted_learned", "pearson_r_log_learned", "(b) formula with learning cost")]
REQ = ["name", "kind", "learner", "n", "N", "R", "primary", "ratio_measured", "ci99_lo", "ci99_hi", "ratio_predicted_oracle",
       "ratio_predicted_learned", "valid", "valid_ppipp", "width_claim_ok", "predicted_before_run"]
YTOP = 1.6
YBOT = 0.65
PINNED = "pinned: primary cell, valid both arms"


def claim_rows(d, L):
    """the rows that carry the C3 statistic: primary cell, valid in both arms, controls excluded (DESIGN v2-C)."""
    return d[(d.learner == L) & (d.primary == 1) & (d.width_claim_ok == 1) & (d.kind != "control_affine")]


def main():
    a = args(__doc__)
    style()
    d = read(a.results, "e4_spectrum.csv", REQ)
    V = read(a.results, "e4_verdict.csv", ["learner", "statistic", "value"])
    S = read(a.results, "e4_sensitivity.csv", ["learner", "variant", "median_abs_log_err_oracle", "median_abs_log_err_learned"])
    d = d[(d["primary"] == 1) & d.learner.isin(LEARNERS) & d.ratio_predicted_oracle.notna()].copy()
    stat = {}
    for L in LEARNERS:
        g = claim_rows(d, L)
        for col, key, _ in PANELS:
            r = float(np.corrcoef(np.log(g[col]), np.log(g.ratio_measured))[0, 1])
            v = V[(V.learner == L) & (V.statistic == key)].value
            if len(v) != 1 or abs(float(v.iloc[0]) - r) > 1e-6:
                sys.exit(f"e4_verdict.csv {L} {key} differs from the value recomputed from e4_spectrum.csv ({r})")
            lx, ly = np.log(g[col].values), np.log(g.ratio_measured.values)
            slope, icpt = np.polyfit(lx, ly, 1)          # OLS of log measured on log predicted over the plotted filled non-control rows
            male = float(np.median(np.abs(ly - lx)))      # as experiment-repo's sensitivity_e4_e6.py: median |log measured - log predicted|
            stat[(L, key)] = (r, len(g), male, float(slope), float(icpt))
            sk = "median_abs_log_err_oracle" if col == "ratio_predicted_oracle" else "median_abs_log_err_learned"
            sv = S[(S.learner == L) & (S.variant == PINNED)][sk]
            if len(sv) != 1 or abs(float(sv.iloc[0]) - male) > 1e-9:
                sys.exit(f"e4_sensitivity.csv {L} {sk} differs from the value recomputed from e4_spectrum.csv ({male})")
    fig, axes = plt.subplots(1, 2, figsize=(FULL_W, 3.45), sharey=True)
    off = {}
    for ax, (col, key, title) in zip(axes, PANELS):
        xlo, xhi = float(np.floor(d[col].min() * 20) / 20) - 0.02, float(np.ceil(d[col].max() * 20) / 20) + 0.02   # limits by the data
        xlo = min(xlo, 0.4)                                 # room on the left for the agreement statistics
        ax.set_xscale("log"), ax.set_yscale("log")
        ax.plot([xlo, xhi], [xlo, xhi], color="0.4", lw=0.7, zorder=1)
        ax.axhspan(*EQUIV, color="0.9", lw=0, zorder=0)
        for L, (mk, colr) in LEARNERS.items():
            for ctrl in (False, True):
                for ok in (False, True):
                    g = d[(d.learner == L) & ((d.kind == "control_affine") == ctrl) & (d.width_claim_ok.astype(bool) == ok)]
                    if g.empty:
                        continue
                    on, up = g[g.ratio_measured <= YTOP], g[g.ratio_measured > YTOP]
                    off[(col, L, ctrl, ok)] = len(up)
                    m = "D" if ctrl else mk
                    ax.errorbar(on[col], on.ratio_measured, yerr=[on.ratio_measured - on.ci99_lo.clip(lower=1e-3), on.ci99_hi - on.ratio_measured],
                                fmt=m, ms=3.2 if m != "D" else 2.8, lw=0.5, capsize=0, color=colr, mfc=colr if ok else "white", mew=0.7,
                                ls="", zorder=3 if ok else 2)
                    if len(up):
                        ax.plot(up[col], [YTOP] * len(up), "^", ms=3.4, color=colr, mfc=colr if ok else "white", mew=0.7, ls="", clip_on=False, zorder=4)
        ax.set_title(title, loc="left")
        ax.set_xlabel("predicted width ratio vs PPI++")
        ax.set_xlim(xlo, xhi), ax.set_ylim(YBOT, YTOP * 1.04)
        ticks = [0.7, 0.8, 0.9, 1.0, 1.2, 1.5]
        xt = [t for t in [0.4, 0.5] + ticks if xlo <= t <= xhi]
        ax.set_xticks(xt, [f"{t:g}" for t in xt])
        ax.set_yticks(ticks, [f"{t:g}" for t in ticks])
        ax.minorticks_off()
        txt = "\n".join(f"{L} ($n$={stat[(L, key)][1]}): $r$ {stat[(L, key)][0]:.2f}, err {stat[(L, key)][2]:.3f}\n"
                        f"   slope {stat[(L, key)][3]:.2f}, int. {stat[(L, key)][4]:+.2f}" for L in LEARNERS)
        ax.text(0.03, 0.85, "filled non-control points,\nfit of log measured on log predicted:\n" + txt, transform=ax.transAxes, ha="left", va="top", fontsize=TICK_PT, linespacing=1.15)
    axes[0].set_ylabel("measured width ratio vs PPI++")
    h = [Line2D([], [], marker=m, ls="", ms=3.2, color=c, label=f"{L} learner") for L, (m, c) in LEARNERS.items()]
    h += [Line2D([], [], marker="D", ls="", ms=2.8, color="0.3", label="affine control"),
          Line2D([], [], marker="o", ls="", ms=3.2, color="0.3", label="valid in both arms"),
          Line2D([], [], marker="o", ls="", ms=3.2, mfc="white", mec="0.3", label="not valid (no claim)"),
          Line2D([], [], marker="^", ls="", ms=3.4, color="0.3", label=f"off scale (> {YTOP:g})")]
    fig.legend(handles=h, loc="lower center", ncol=4, handletextpad=0.2, columnspacing=1.0, labelspacing=0.2, borderaxespad=0.1)
    fig.tight_layout(pad=0.4, w_pad=0.8, rect=(0, 0.13, 1, 1))
    save(fig, a.out, "fig3_spectrum.pdf")
    write_caption(a.out, d, stat, off)


def write_caption(out, d, stat, off):
    """caption suggestion; every count from the plotted rows and the verdict file; the two predictions are defined as in
    experiment-repo's scripts/e4_predict.py (predicted_ratio_vs_ppipp; ratio_learned_pred)"""
    sp = d[d.learner == "spline"]
    Rs = sorted(d.R.unique())
    pools = "; ".join(f"{k} ($n$={int(g.n.iloc[0])}, $N$={int(g.N.iloc[0])}, {int(g.width_claim_ok.sum())} of {len(g)} filled)" for k, g in sp.groupby("pool"))
    nvalid = {L: int((d[d.learner == L].width_claim_ok == 1).sum()) for L in LEARNERS}
    offL = {L: sum(v for (c, l, _, _), v in off.items() if l == L and c == "ratio_predicted_oracle") for L in LEARNERS}
    cap = ("Measured against predicted width ratio of the pooled recalibrated estimator over shipped PPI++ (paired, same draws; Wald $z$ interval; "
           f"{' / '.join(str(int(r)) for r in Rs)} repetitions per cell), one point per predictor and learner at the primary cell of its pool. "
           f"Pools and their primary cells (spline learner; filled = valid coverage in both arms): {pools}. {len(sp)} predictors, built from {sp.pool.nunique()} pools by distortions of the benchmark predictor, "
           f"of which {int((sp.kind == 'control_affine').sum())} are affine controls (diamonds; expected ratio near 1); learners: cubic spline in $f$ (spline) and spline plus linear covariates (additive). "
           "Both predictions were committed before any E4 interval was run. "
           "(a): the closed-form ratio of the efficient interval with known $g$ to shipped PPI++ at this $(n,N)$, from the population quantities, without the cost of learning $g$; "
           "(b): the predicted ratio of the cross-fitted pooled estimator to shipped PPI++ including the first-order cost of learning $g$. "
           "Bars: 99\\% intervals of the paired mean ratio; shaded: equivalence band 0.97--1.03. "
           f"Filled: valid coverage in both arms ({nvalid['spline']} spline and {nvalid['add']} additive points, controls included); hollow: coverage not valid in at least one arm, no width claim; "
           f"all primary cells are drawn. Above {YTOP:g} (largest measured ratio {d.ratio_measured.max():.0f}) {offL['spline']} spline and {offL['add']} additive points are drawn as triangles on the top edge. "
           "Printed, over the filled non-control points: Pearson $r$ of the logs (the statistic of the pinned verdict), err = median absolute log error $\\mathrm{median}\\,|\\log(\\text{measured}/\\text{predicted})|$, "
           "and slope and intercept of the least-squares line of log measured on log predicted (exact agreement: slope 1, intercept 0; computed in this figure's script from the plotted rows, err checked against \\texttt{e4\\_sensitivity.csv}). "
           "The valid points are a subset selected on an outcome (coverage), so the statistics describe agreement where coverage is valid only.")
    open(os.path.join(out, "fig3_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
