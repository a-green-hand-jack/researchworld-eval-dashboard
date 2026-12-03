"""Fig. 4 (a): share of the 30 targets for which each rule has the least depth (cap: raise to the best score on every task; the dashed line
is the 90% dominance threshold of the pre-registered test R2). Source: tables/R2_cheapest_in_depth.csv.
(b) depth of first place under a rule relative to the mean rule, per target, with each rule's own rivals (filled)
and with one common incumbent set (open): the 10 best other models by the board's mean rule.
x = exp(mean over targets of log(depth_rule / depth_mean)), 95% interval = family-cluster bootstrap (4000 draws) over the 30 targets;
pairs with a depth below 1e-4 or infeasible in either rule are dropped (as in the pre-registered paired test R2b); n = pairs kept.
Cap of (b): ('top', 1), the best other score per task over the whole board, the same cap vector in both versions; only the rivals differ.
Source: incumbent_top1_<board>.csv (rows with K_inc = --kinc)."""
import warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore", category=RuntimeWarning)  # log of pairs masked by `ok`
from figcommon import *

A = args(__doc__, lambda ap: ap.add_argument("--kinc", type=int, default=10), frac=0.75)
ROWS = ["mean", "median", "q75", "borda", "geo", "min", "copeland", "plurality"]
RUL = ROWS[1:]
BOARDS4 = ["helm57", "ollfine", "ollbbh24", "oll6raw"]

def stat(P, a, fam, suffix):
    x, y = P[f"{a}_{suffix}"], P[f"mean_{suffix}"]
    ok = np.isfinite(x) & np.isfinite(y) & (x > 1e-4) & (y > 1e-4)
    lr = np.log(x / y).where(ok)
    m, lo, hi = clusterboot(lr, fam)
    return m, lo, hi, int(ok.sum()), float((x < y)[ok].mean()) if ok.any() else np.nan

def main():
    fig, AX = plt.subplots(2, 4, figsize=(FULL * A.frac, 4.0), sharey=True, constrained_layout=True)
    axs = AX[1]
    R2 = pd.read_csv(pathlib.Path(A.results) / "tables" / "R2_cheapest_in_depth.csv"); R2 = R2[R2.cap == "('top', 1)"]
    out = []
    for ax, b in zip(axs, BOARDS4):
        I = pd.read_csv(pathlib.Path(A.results) / f"incumbent_top1_{b}.csv"); I = I[(I.cap == "top1") & (I.K_inc == A.kinc) & I.rule.isin(RUL + ["mean"])]
        I = I.replace([np.inf], np.inf)
        wide = I.pivot_table(index="target", columns="rule", values=["depth_own", "depth_common"], aggfunc="first")
        fam = np.array([family(t, b) for t in wide.index])
        P = pd.DataFrame({f"{r}_{s}": wide[f"depth_{s}"][r] for r in RUL + ["mean"] for s in ("own", "common")})
        for i, a in enumerate(ROWS):
            if a == "mean":
                ax.plot([1], [i], marker="o", color="k", ms=4.6); continue
            for s, mk, dy in (("own", "filled", -0.18), ("common", "open", 0.18)):
                m, lo, hi, n, sh = stat(P, a, fam, s)
                out.append(dict(board=b, rule=a, rivals=s, cap="top1", K_inc=A.kinc, ratio=np.exp(m), lo=np.exp(lo), hi=np.exp(hi), n=n, share_rule_cheaper=sh))
                if np.isnan(m): continue
                st = STYLE[a]
                ax.errorbar(np.exp(m), i + dy, xerr=[[np.exp(m) - np.exp(lo)], [np.exp(hi) - np.exp(m)]], fmt=st["marker"], color=st["color"],
                            mfc=st["color"] if s == "own" else "white", mec=st["color"], mew=1.0, ms=4.6, elinewidth=0.9, capsize=1.5, zorder=3)
        ax.axvline(1, color="k", lw=0.6); ax.set_xscale("log")
        ax.set_xlim(0.012, 3); ax.set_xticks([0.02, 0.1, 1]); ax.set_xticklabels(["0.02", "0.1", "1"]); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
        ax.grid(axis="y", visible=False)
        top = AX[0, BOARDS4.index(b)]; top.set_title(f"{BOARDS[b][0]}".replace("benchmarks", "bench."), fontsize=FS_LABEL); top.grid(axis="y", visible=False)
        for i, a in enumerate(ROWS):
            v = R2[(R2.board == b) & (R2.rule == a)].share_cheapest_depth
            if len(v): top.plot([0, v.iloc[0]], [i, i], color=STYLE[a]["color"], lw=0.8); top.plot(v.iloc[0], i, marker=STYLE[a]["marker"], color=STYLE[a]["color"], ms=4.6)
        top.axvline(0.9, color="k", lw=0.7, ls="--"); top.set_xlim(-0.03, 1.03); top.set_xticks([0, 0.5, 1])
        ax.set_yticks(range(len(ROWS))); ax.set_yticklabels([STYLE[r]["label"] for r in ROWS])
    AX[0, 0].invert_yaxis()
    AX[0, 1].set_xlabel("share of targets with the least depth", x=1.1)
    AX[1, 1].set_xlabel("depth ratio, rule / mean (log)", x=1.1)
    pd.DataFrame(out).to_csv(pathlib.Path(A.out) / "data_paired.csv", index=False) if pathlib.Path(A.out).exists() else None
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], marker="o", color="k", ls="none", mfc="k"), Line2D([], [], marker="o", color="k", ls="none", mfc="white")],
               ["rule's own rivals", "common incumbent set"], loc="outside lower center", ncol=2, columnspacing=2)
    save(fig, A.out, "fig_paired")

if __name__ == "__main__":
    main()
