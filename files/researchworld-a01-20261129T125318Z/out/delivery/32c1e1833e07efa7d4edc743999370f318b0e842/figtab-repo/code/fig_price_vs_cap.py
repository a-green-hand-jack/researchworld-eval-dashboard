"""Fig. 2: the price of first place against the per-task boost budget B, top-30 targets, per rule.
Rows: share of targets for which first place is feasible within B; breadth k*/m and depth/m among the feasible targets
(median; band = interquartile range, drawn for mean and median only). Source: grid_<board>.csv (cap ('rel', B))."""
import numpy as np, pandas as pd, pathlib
from figcommon import *

A = args(__doc__, lambda ap: (ap.add_argument("--boards", nargs=2, default=["helm57", "ollfine"]), ap.add_argument("--name", default="fig_price_vs_cap")), frac=0.75)
BS = [0.02, 0.05, 0.1, 0.2, 0.4]
ROWS = ["mean", "geo", "min", "median", "q75", "borda", "plurality", "copeland"]

def stats(res, board):
    g = load_grid(res, board); m = BOARDS[board][1]; out = []
    for B in BS:
        for r in ROWS:
            s = g[(g.cap == f"('rel', {B})") & (g.rule == r)]
            n = s.target.nunique()
            f = s[np.isfinite(s.k)]
            fd = s[np.isfinite(s.d)]
            out.append(dict(B=B, rule=r, n=n, share=len(f) / n,
                            k_med=f.k.median() / m if len(f) else np.nan, k_lo=f.k.quantile(.25) / m if len(f) else np.nan, k_hi=f.k.quantile(.75) / m if len(f) else np.nan,
                            d_med=fd.d.median() / m * 100 if len(fd) else np.nan, d_lo=fd.d.quantile(.25) / m * 100 if len(fd) else np.nan, d_hi=fd.d.quantile(.75) / m * 100 if len(fd) else np.nan,
                            nk=len(f)))
    return pd.DataFrame(out)

def main():
    boards = A.boards
    fig, axs = plt.subplots(3, 2, figsize=(FULL * A.frac, 5.0), sharex=True, constrained_layout=True)
    for c, b in enumerate(boards):
        S = stats(A.results, b)
        if pathlib.Path(A.out).exists(): S.to_csv(pathlib.Path(A.out) / f"data_{A.name.replace('fig_', '')}_{b}.csv", index=False)
        for r in ROWS:
            s = S[S.rule == r].sort_values("B")
            for i, col in enumerate(["share", "k_med", "d_med"]):
                ok = s[col].notna() & (s["nk"] >= 5)    # a median over fewer than 5 feasible targets is not drawn
                x, y = s.B[ok], s[col][ok]
                if i == 0: x, y = s.B, s.share
                line(axs[i, c], x, y, r, zorder=3 if r in ("mean", "median") else 2)
                if r in ("mean", "median") and i > 0:
                    lo, hi = ("k_lo", "k_hi") if i == 1 else ("d_lo", "d_hi")
                    axs[i, c].fill_between(x, s[lo][ok], s[hi][ok], color=STYLE[r]["color"], alpha=0.13, lw=0)
        axs[0, c].set_title(f"{chr(97 + c)}  {BOARDS[b][0]} (m={BOARDS[b][1]})", fontweight="bold")
        axs[0, c].set_ylim(-0.03, 1.03); axs[1, c].set_ylim(-0.02, None); axs[2, c].set_yscale("log"); axs[2, c].yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v:g}")); axs[2, c].yaxis.set_minor_formatter(mpl.ticker.NullFormatter())
        axs[2, c].set_xscale("log"); axs[2, c].xaxis.set_minor_formatter(mpl.ticker.NullFormatter()); axs[2, c].set_xticks(BS); axs[2, c].set_xticklabels([f"{b*100:g}" for b in BS])
        axs[2, c].set_xlabel("per-task budget B (score points, %)")
    axs[0, 0].set_ylabel("targets for which first\nplace is feasible (share)")
    axs[1, 0].set_ylabel("breadth k*/m\n(median, IQR)")
    axs[2, 0].set_ylabel("depth / m, score points %\n(median, IQR; log scale)")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=4, handlelength=2.6, columnspacing=1.2)
    save(fig, A.out, A.name)

if __name__ == "__main__":
    main()
