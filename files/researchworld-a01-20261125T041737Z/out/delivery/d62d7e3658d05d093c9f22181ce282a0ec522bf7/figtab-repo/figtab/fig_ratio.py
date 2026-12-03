"""Fig. 2 (headline): the ratio R_t = CFP_Borda / CFP_mean is not constant across targets, and the Borda price is the relaxation rho_t.
(a, b) R by the target's mean-rank (ranks 2..20; R is undefined at rank 1), (a) in points, (b) in z-units, one marker per target
(circle HELM, square OLL; R = 0 is an open marker on the floor line, a log axis cannot hold it). Dashed line R = 1: Borda as dear as the mean.
Two intervals per target: thin line = 95% score-noise bootstrap interval (lo-hi; an upper bound on the noise, not centred on R);
thick line = range over 80% family-cluster subsamples of the rivals (lo_field-hi_field). Both are clipped to the window.
(c) CFP_Borda, all targets of rank >= 2 (every target of ratio.csv with rank >= 2), against the relaxation rho_t (column relaxed_lb: exact lower bound on CFP_Borda from the pass-count relaxation; added
after the first results, post hoc), points, log-log, line y = x, Spearman rank correlation over the plotted targets per leaderboard
(both quantities grow with the target's rank, so the correlation is not a test of the fit). Targets with a value 0 are open markers on the floor lines.
Size: text width x 2.3 in (page budget of paper-repo). Input: ratio.csv (field 'all')."""
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

from figtab import style as S

SHAPE = {"helm_mmlu": "o", "oll": "s"}
SHORT = {"helm_mmlu": "HELM MMLU", "oll": "OLL"}
FLOOR, CEIL = 0.006, 6.0


def panel_rank(ax, d, unit, jitter):
    for b, dx in jitter.items():
        x = d[d.leaderboard == b]
        if x.empty:
            continue
        col = S.BOARDS[b][1]
        xr = x.rank0 + dx
        ax.vlines(xr, x.lo.clip(lower=FLOOR), x.hi.clip(upper=CEIL), color=col, lw=.5, alpha=.5)
        ax.vlines(xr, x.lo_field.clip(lower=FLOOR), x.hi_field.clip(upper=CEIL), color=col, lw=1.6, alpha=.45)
        pos = x.R > FLOOR
        ax.plot(xr[pos], x.R[pos], SHAPE[b], ms=3.0, color=col, ls="none", zorder=3)
        if (~pos).any():
            ax.plot(xr[~pos], [FLOOR] * int((~pos).sum()), SHAPE[b], ms=3.0, mfc="white", color=col, ls="none", zorder=3)
    ax.axhline(1, color="k", lw=.5, ls="--")
    ax.set_yscale("log")
    ax.set_ylim(FLOOR * 0.75, CEIL)
    S.plain_log(ax, "y", minor_labels=True)
    ax.set_xlim(1.2, 20.8)
    ax.set_xticks([2, 5, 10, 15, 20])
    ax.set_xlabel("target mean-rank")


def panel_rho(ax, d, stats):
    lo = FLOOR
    allv = []
    for b in SHAPE:
        x = d[d.leaderboard == b]
        col = S.BOARDS[b][1]
        pos = x[(x.relaxed_lb > lo) & (x.cfp_borda > lo)]
        ax.plot(pos.relaxed_lb, pos.cfp_borda, SHAPE[b], ms=3.0, color=col, ls="none", zorder=3)
        zero = x[(x.relaxed_lb <= lo) & (x.cfp_borda > lo)]
        ax.plot([lo] * len(zero), zero.cfp_borda, SHAPE[b], ms=3.0, mfc="white", color=col, ls="none", zorder=3)
        both0 = x[(x.relaxed_lb <= lo) & (x.cfp_borda <= lo)]
        ax.plot([lo] * len(both0), [lo] * len(both0), SHAPE[b], ms=3.0, mfc="white", color=col, ls="none", zorder=3)
        allv += list(x.relaxed_lb) + list(x.cfp_borda)
        rho, p = spearmanr(x.relaxed_lb, x.cfp_borda)
        stats[b] = {"spearman": float(rho), "p": float(p), "n": int(len(x))}
    hi = max(allv) * 1.6
    ax.plot([lo, hi], [lo, hi], color="k", lw=.5, ls="--")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo * 0.75, hi)
    ax.set_ylim(lo * 0.75, hi)
    S.plain_log(ax, "x")
    S.plain_log(ax, "y")
    ax.set_xticks([0.01, 0.1, 1, 10, 100])
    ax.set_yticks([0.01, 0.1, 1, 10, 100])
    ax.set_xlim(lo * 0.75, hi)
    ax.set_ylim(lo * 0.75, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("relaxation ρ (points)")
    ax.set_ylabel("CFP(Borda) (points)")
    txt = "\n".join(f"{SHORT[b].split()[0]} Spearman {stats[b]['spearman']:.4f}" for b in SHAPE)
    ax.text(0.97, 0.04, txt, transform=ax.transAxes, va="bottom", ha="right")


def main():
    p = S.parser(__doc__)
    p.add_argument("--field", default="all")
    p.add_argument("--height", type=float, default=2.3)
    p.add_argument("--max-rank", type=int, default=20, help="targets with 2 <= rank <= this (the ranked target set of the CIs)")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    df, m1 = S.load(a.results, "ratio", ["leaderboard", "target", "rank0", "field", "unit", "R", "lo", "hi", "lo_field", "hi_field",
                                          "cfp_borda", "cfp_mean", "relaxed_lb"],
                    {"leaderboard": S.BOARDS, "unit": ["points", "z"]})
    df = df[(df.field == a.field) & (df.rank0 >= 2)]  # (b) uses every target of rank >= 2; (a) only ranks <= max_rank
    if df.empty:
        raise SystemExit(f"no rows for field {a.field}")
    fig = plt.figure(figsize=(a.text_width, a.height), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 0.95, 1.0])
    axa, axz, axr = (fig.add_subplot(gs[0, i]) for i in range(3))
    jitter = {"helm_mmlu": -0.2, "oll": 0.2}
    dr = df[df.rank0 <= a.max_rank]
    pts = dr[dr.unit == "points"]
    allpts = df[df.unit == "points"]
    panel_rank(axa, pts, "points", jitter)
    panel_rank(axz, dr[dr.unit == "z"], "z", jitter)
    axa.set_ylabel("R = CFP(Borda) / CFP(mean)")
    axa.set_title("(a) cost in points")
    axz.set_title("(b) cost in z-units")
    axz.tick_params(labelleft=False)
    stats = {}
    panel_rho(axr, allpts, stats)
    axr.set_title("(c) Borda price vs ρ")
    hs = [plt.Line2D([], [], ls="none", marker=SHAPE[b], color=S.BOARDS[b][1], ms=3.0) for b in SHAPE]
    ls = [f"{SHORT[b]} (targets: a,b {int((pts.leaderboard == b).sum())}; c {int((allpts.leaderboard == b).sum())})" for b in SHAPE]
    hs += [plt.Line2D([], [], ls="none", marker="o", mfc="white", color="k", ms=3.0),
           plt.Line2D([], [], color="k", lw=.5, alpha=.5), plt.Line2D([], [], color="k", lw=1.6, alpha=.45),
           plt.Line2D([], [], color="k", lw=.5, ls="--")]
    ls += ["value 0", "score-noise 95% (a,b)", "family 80% (a,b)", "R = 1 (a,b), y = x (c)"]
    fig.legend(hs, ls, loc="outside lower center", ncol=4, handlelength=1.4, columnspacing=0.8, handletextpad=0.4)
    S.save(fig, a.out, "fig2_points_vs_ranks", {"ratio": m1, "field": a.field, "max_rank": a.max_rank, "spearman_cfp_borda_vs_rho": stats})


if __name__ == "__main__":
    main()
