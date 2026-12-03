"""Appendix figure A (the density predictor, not supported): R_t = CFP_Borda / CFP_mean against the density statistic pi_t / g_t, log-log,
one point per target, one panel per unit (points, z-units). Input: ratio.csv, ratio_null.csv.
Dashed line R=1 (Borda as dear as the mean). Shaded bands: range of R over null datasets
(column permutation, filled; factor model, outlined) at each pi/g. Bars: lo-hi columns (score-noise bootstrap; not centred on R)."""
import matplotlib.pyplot as plt
import numpy as np

from figtab import style as S


def main():
    p = S.parser(__doc__)
    p.add_argument("--field", default="all")
    p.add_argument("--max-rank", type=int, default=20, help="targets with 2 <= rank <= this (the ranked target set of the CIs)")
    a = p.parse_args()
    S.apply_rc(a.font_pt)
    df, m1 = S.load(a.results, "ratio", ["leaderboard", "target", "rank0", "field", "unit", "R", "lo", "hi", "pi_over_g"],
                    {"leaderboard": S.BOARDS, "unit": ["points", "z"]})
    nu, m2 = S.load(a.results, "ratio_null", ["leaderboard", "unit", "null", "x", "lo", "hi", "mid"],
                    {"leaderboard": S.BOARDS, "unit": ["points", "z"], "null": ["colperm", "factor"]})
    df = df[(df.field == a.field) & (df.rank0 >= 2) & (df.rank0 <= a.max_rank)].dropna(subset=["R", "pi_over_g"])
    units = [u for u in ("points", "z") if u in set(df.unit)]
    if df.empty:
        raise SystemExit(f"no rows for field {a.field}")
    FLOOR, CEIL = 0.005, 6.0
    zeros = []
    fig, axs = S.newfig(a.text_width, 3.0, 1, len(units), sharey=True)
    for ax, u in zip(axs[0], units):
        for b in S.BOARDS:
            d = df[(df.leaderboard == b) & (df.unit == u)]
            if d.empty:
                continue
            col = S.BOARDS[b][1]
            for nname in ("colperm", "factor"):
                n = nu[(nu.leaderboard == b) & (nu.unit == u) & (nu.null == nname)].sort_values("x")
                if n.empty:
                    continue
                if nname == "colperm":
                    ax.fill_between(n.x, n.lo, n.hi, color=col, alpha=.18, lw=0)
                else:
                    ax.plot(n.x, n.lo, color=col, lw=.6, ls=":")
                    ax.plot(n.x, n.hi, color=col, lw=.6, ls=":")
            # the bootstrap interval is not centred on the point estimate (noise is added to noisy scores): draw it as a bar
            # (bars are clipped to the window; R = 0 cannot sit on a log axis and is drawn open on the floor line)
            ax.vlines(d.pi_over_g, d.lo.clip(lower=FLOOR), d.hi.clip(upper=CEIL), color=col, lw=.5, alpha=.4)
            mk = {"helm_mmlu": "o", "oll": "s", "oll_sub": "^"}[b]
            pos = d[d.R > FLOOR]
            ax.plot(pos.pi_over_g, pos.R, mk, ms=2.8, color=col, ls="none", label=S.BOARDS[b][0].split(" (")[0] + f" (n={len(d)})")
            zero = d[d.R <= FLOOR]
            if len(zero):
                ax.plot(zero.pi_over_g, [FLOOR] * len(zero), mk, ms=2.8, mfc="white", color=col, ls="none")
                zeros.append(len(zero))
        ax.set_ylim(FLOOR * 0.7, CEIL)
        ax.axhline(1, color="k", lw=.5, ls="--")
        ax.set_xscale("log")
        ax.set_yscale("log")
        S.plain_log(ax, "x", minor_labels=True)
        S.plain_log(ax, "y", minor_labels=True)
        ax.set_xlabel("density statistic π/g (per target)")
        ax.set_title("cost in points" if u == "points" else "cost in z-units")
    axs[0][0].set_ylabel("R = CFP(Borda) / CFP(mean)")
    S.legend_below(fig, axs[0][0], len(S.BOARDS))
    S.save(fig, a.out, "figA_density", {"ratio": m1, "ratio_null": m2, "field": a.field})


if __name__ == "__main__":
    main()
