"""Fig. 4 (claim C3): coverage and width of the nominal-90% intervals at n in {50, 100}, one column per protocol (top-k, family).
Top row: coverage pooled over the protocol's benchmarks, weighted by test units. Bottom row: interval width relative to the random-subset mean's Wald
interval of the same benchmark and n (weighted geometric mean over benchmarks). Read from results/summary/coverage.csv (variant main).
The plug-in has no interval. Usage: fig4_coverage.py RESULTS_DIR OUT.pdf"""
import sys, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, pandas as pd
import style

METHODS = ["random_mean", "aipw_crossfit", "twophase_uniform"]
KIND = {"wald": ("Wald", "#0072B2", "o"), "bootstrap": ("bootstrap", "#D55E00", "s"), "bernstein": ("empirical Bernstein", "#009E73", "^")}
PROTO = {"topk": "Extrapolation (top-k)", "family": "Interpolation (family)"}
NS = (50, 100)


def pooled(c, protocol):
    """rows: (method, interval, n) -> coverage (units-weighted mean), width ratio to the random-subset mean's Wald width (units-weighted geometric mean)"""
    c = c[(c.variant == "main") & (c.protocol == protocol) & c.method.isin(METHODS) & c.n.isin(NS)].copy()
    ref = c[(c.method == "random_mean") & (c.interval == "wald")].set_index(["benchmark", "n"]).width
    c["wr"] = np.log(c.width.values / ref.reindex(pd.MultiIndex.from_frame(c[["benchmark", "n"]])).values)
    g = c.groupby(["method", "interval", "n"]).apply(lambda d: pd.Series(dict(
        cov=np.average(d.coverage, weights=d.units), width=float(np.exp(np.average(d.wr, weights=d.units))), nb=len(d))), include_groups=False)
    return g.reset_index()


def main(results, out):
    style.apply()
    c = pd.read_csv(f"{results}/summary/coverage.csv")
    fig, axs = plt.subplots(2, 2, figsize=(style.COL - 0.3, 2.55), sharex=True, gridspec_kw=dict(height_ratios=[1, 1], hspace=0.12, left=0.14, right=0.99, top=0.93, bottom=0.34))
    for j, p in enumerate(PROTO):
        g = pooled(c, p)
        for i, (col, yl) in enumerate((("cov", "coverage"), ("width", "width, × random-mean\nWald width"))):
            ax = axs[i, j]
            for mi, m in enumerate(METHODS):
                for ki, (iv, (lab, colr, mk)) in enumerate(KIND.items()):
                    for n in NS:
                        r = g[(g.method == m) & (g.interval == iv) & (g.n == n)]
                        if r.empty: continue
                        x = mi + (ki - 1) * 0.22 + (0.07 if n == 100 else -0.07)
                        ax.plot(x, r[col].iloc[0], marker=mk, color=colr, mfc=colr if n == 100 else "white", ms=4.5, ls="none", mew=1.0)
            if i == 0: ax.axhline(0.9, color="k", lw=0.8, ls="--"); ax.set_ylim(0.78, 1.0); ax.set_title(PROTO[p])
            else: ax.axhline(1, color="0.5", lw=0.8); ax.set_yscale("log"); ax.set_ylim(0.6, 6); ax.set_yticks([0.7, 1, 2, 4]); ax.set_yticklabels(["0.7", "1", "2", "4"]); ax.minorticks_off()
            if j == 0: ax.set_ylabel(yl, fontsize=style.MIN_PT)
            ax.set_xticks(range(len(METHODS))); ax.grid(axis="x", alpha=0)
    for ax in axs[1]: ax.set_xticklabels(["random-subset\nmean", "cross-fitted\nAIPW", "two-phase\n(uniform π)"])
    hs = [plt.Line2D([], [], color=v[1], marker=v[2], ls="none", ms=4.5) for v in KIND.values()] + [plt.Line2D([], [], color="0.3", marker="o", mfc="white", ls="none", ms=4.5), plt.Line2D([], [], color="0.3", marker="o", ls="none", ms=4.5)]
    fig.legend(hs, [v[0] for v in KIND.values()] + ["n = 50", "n = 100"], loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.55, 0.0), columnspacing=0.9, handletextpad=0.1)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
