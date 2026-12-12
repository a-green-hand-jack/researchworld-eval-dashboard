"""(E6/E8, claim C4): achieved coverage of the nominal 90 % interval (a: random search over pool C; b: outcome-dependent search: successive halving over pool C,
adaptive proposal over pools A and B, which are the only pools with that procedure) and mean width of the intervals of (a) (c). Halving and adaptive-proposal cells
carry `adaptive == True`; halving has partial traces, so AKM, shrinkage and Ladder are not available there.
Source: results/cells_<arm>.csv, protocol rows at alpha = 0.10. Light marks: one per (n, K) cell, larger = larger K (area grows with log2 K); filled mark: all cells pooled
(replicates weighted, Wilson interval of the pooled binomial, descriptive only: replicates from one finite universe are dependent)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib.ticker

ARM, ALPHA = "real", 0.10
FILE = f"cells_{ARM}.csv"
ORDER = ["naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "eb", "ladder", "holdout", "crossfit"]   # post-processing, then redesign


# panels: (title, [(label, pool, search_proc, marker, y offset)])
PANELS = [("random search, pool C", [("random, pool C", "C", "random", None, 0.0)]),
          ("outcome-dependent search", [("halving, pool C", "C", "sh", "o", -0.26), ("adaptive proposal, pool A", "A", "adaptive", "^", 0.0), ("adaptive proposal, pool B", "B", "adaptive", "D", 0.26)])]


def main():
    style.apply()
    df = read(FILE); df = df[np.isclose(df.alpha, ALPHA)]
    fig, axs = plt.subplots(1, 3, figsize=(style.TEXT_W, 2.6), sharey=True, layout="constrained", gridspec_kw={"width_ratios": [1.15, 1.15, 1]})
    protos = [p for p in ORDER if df[(df.protocol == p) & (df.pool == "C") & (df.search_proc == "random")].coverage2.notna().any()]   # Ladder returns a point estimate only
    y = {p: i for i, p in enumerate(protos)}
    plotted = []
    for ax, (title, series) in zip(axs[:2], PANELS):
        for lab, pool, proc, mk, off in series:
            d = df[(df.pool == pool) & (df.search_proc == proc)]
            for p in protos:
                g = d[d.protocol == p]
                if g.empty or g.coverage2.isna().all():
                    continue
                m = mk or "o"
                ax.scatter(g.coverage2, np.full(len(g), y[p] + off), s=2 + 3.5 * np.log2(g.K), color="0.45", alpha=0.45, lw=0, zorder=2, marker=m)
                c, lo, hi, nn = pooled_coverage(g)
                ax.errorbar([c], [y[p] + off], xerr=[[c - lo], [hi - c]], marker=m, color="black", ms=3.5, capsize=1.2, elinewidth=0.7, zorder=3, label=lab if p == protos[0] else None)
                plotted.append(g[["src_row", "pool", "search_proc", "protocol", "n", "K", "n_reps", "coverage2"]].assign(src_file=FILE, level="cell"))
                plotted.append(pd.DataFrame([dict(pool=pool, search_proc="pooled", proc=proc, protocol=p, coverage2=c, cov2_lo=lo, cov2_hi=hi, n_reps=nn, level="pooled", src_file=FILE)]))
        ax.axvline(1 - ALPHA, color="black", lw=0.7, ls="--")
        ax.set_xlim(0.2, 1.03); ax.set_xlabel("achieved coverage"); ax.set_title(title, fontsize=style.LABEL_PT)
    lo_x = float(np.floor(10 * min(q["coverage2"].min() for q in plotted if "coverage2" in q and q["coverage2"].notna().any())) / 10)
    for ax in axs[:2]:
        ax.set_xlim(min(0.2, lo_x), 1.03); ax.set_xticks([t for t in np.arange(0, 1.01, 0.2) if t >= min(0.2, lo_x) - 1e-9])
    h, l = axs[1].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=3, fontsize=style.MIN_PT, handlelength=1.0, columnspacing=1.0, handletextpad=0.3)
    ax = axs[2]
    for p in protos:
        g = df[(df.protocol == p) & (df.pool == "C") & (df.search_proc == "random")]
        m0 = "o"
        ax.scatter(pts(g.width_mean), np.full(len(g), y[p]), s=2 + 3.5 * np.log2(g.K), color="0.45", alpha=0.45, lw=0, zorder=2)
        m = np.average(g.width_mean, weights=g.n_reps)
        ax.plot([pts(m)], [y[p]], marker=m0, color="black", ms=3.5, ls="none", zorder=3)
        plotted.append(g[["src_row", "pool", "search_proc", "protocol", "n", "K", "n_reps", "width_mean"]].assign(src_file=FILE, level="cell"))
        plotted.append(pd.DataFrame([dict(pool="C", search_proc="pooled", proc="random", protocol=p, width_mean=m, n_reps=g.n_reps.sum(), level="pooled", src_file=FILE)]))
    ax.set_xscale("log"); ax.set_xticks([1, 3, 10, 30]); ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.set_xlabel("mean interval width (points)"); ax.set_title("width, random search", fontsize=style.LABEL_PT)
    axs[0].set_yticks(range(len(protos))); axs[0].set_yticklabels([PROTO_LABEL[p] for p in protos]); axs[0].invert_yaxis()
    for a in axs:
        a.grid(axis="y", alpha=0)
    nred = [i for i, p in enumerate(protos) if p in ("holdout", "crossfit")]
    if nred:
        for a in axs[:2]:
            a.axhline(min(nred) - 0.5, color="black", lw=0.4)
    save_figure(fig, "fig_E6_coverage", pd.concat(plotted, ignore_index=True), [FILE])


if __name__ == "__main__":
    main()
