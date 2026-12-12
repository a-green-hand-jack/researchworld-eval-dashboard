"""Fig 4 (claim H2: graph-cluster randomisation lowers the RMSE of the regression GATE estimator relative to Bernoulli
only when the graph is clusterable and the clusters are many enough to randomise; with few clusters it is worse).

RMSE ratio (design / Bernoulli, ols_frac) vs the between-cluster edge share `mix` of the DC-SBM, one line per number of
clusters kc, one panel per mechanism (h2). Complete randomisation shown as a grey line for reference.
Ratio interval: 95% t-interval on log(MSE_design / MSE_bern) from per-graph-draw MSEs (independent draws per cell), halved for RMSE.
The black dotted line is the same design with clusters recovered from the graph by Louvain instead of planted (h2r; one run
per mix, nc varies from about 50 down to 9 as the planted structure fades), compared with the same Bernoulli cell.
Usage: python3 -I figtab/fig4_design.py RESULTS_ROOT OUT.pdf   (RESULTS_ROOT holds h2/*.csv.gz and h2r/*.csv.gz)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
import style, load

def ratio(num, den):
    r = np.sqrt(num.mse / den.mse)
    se = np.sqrt((num.mse_se / num.mse) ** 2 + (den.mse_se / den.mse) ** 2)
    t = stats.t.ppf(0.975, np.minimum(num.G, den.G) - 1)
    return r, r * np.exp(-t * se / 2), r * np.exp(t * se / 2)

def main(root, out):
    style.apply()
    df = load.load_exp(root, "h2")

    s = load.cell_summary(df, "ols_frac", by=("cell",))
    rec = load.cell_summary(load.load_exp(root, "h2r"), "ols_frac", by=("cell",))
    rec["mix"] = rec.cell.str.extract(r"_mix([\d.]+)_")[0].astype(float)
    rec["mech"] = rec.cell.str.extract(r"_mix[\d.]+_(\w+?)_gcr")[0]
    s["mix"] = s.cell.str.extract(r"_mix([\d.]+)_")[0].astype(float)
    s["mech"] = s.cell.str.extract(r"_mix[\d.]+_(\w+?)_(?:bern|complete|gcr)")[0]
    s["kc"] = s.cell.str.extract(r"_gcr(\d+)$")[0]
    mixes = sorted(s.mix.unique()); pos = {m: i for i, m in enumerate(mixes)}
    mechs = [("linear", "(a) linear response"), ("mild_convex", "(b) mildly convex response")]
    fig, axs = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.42), sharey=True, gridspec_kw=dict(wspace=0.08))
    kcs = sorted(s.kc.dropna().unique(), key=int)
    mk = dict(zip(kcs, "^vDP")); ls = dict(zip(kcs, ["-", "--", "-.", ":"]))
    for ax, (mech, title) in zip(axs, mechs):
        m = s[s.mech == mech]
        bern = m[m.cell.str.contains("_bern")].set_index("mix")
        for kind, lab in (("complete", "Complete"),):
            c = m[m.cell.str.contains("_complete")].set_index("mix").loc[mixes]
            r, lo, hi = ratio(c, bern.loc[mixes])
            ax.plot([pos[x] for x in mixes], r, color=style.COL["complete"], marker="s", ms=3, lw=0.9, label=lab)
        for kc in kcs:
            c = m[m.kc == kc].set_index("mix").loc[mixes]
            r, lo, hi = ratio(c, bern.loc[mixes])
            x = np.array([pos[v] for v in mixes])
            ax.errorbar(x, r, yerr=[r - lo, hi - r], color=style.COL["gcr"], marker=mk[kc], ls=ls[kc], ms=3, lw=0.9,
                        elinewidth=0.5, label=f"Graph-cluster, {kc} clusters")
        c = rec[(rec.mech == mech) & rec.cell.str.endswith("_gcr")].set_index("mix").loc[mixes]
        r, lo, hi = ratio(c, bern.loc[mixes])
        ax.errorbar(np.array([pos[v] for v in mixes]), r, yerr=[r - lo, hi - r], color="k", marker="o", mfc="white", ls=(0, (1, 1)),
                    ms=3, lw=0.8, elinewidth=0.5, label="Graph-cluster, recovered (Louvain)")
        ax.axhline(1, color="k", lw=0.6)
        ax.set_yscale("log"); ax.set_xticks(range(len(mixes))); ax.set_xticklabels([f"{x:g}" for x in mixes])
        ax.set_xlabel("between-cluster edge share"); ax.set_title(title, loc="left")
        ax.yaxis.set_minor_formatter(plt.NullFormatter())
    axs[0].set_ylabel("RMSE ratio to Bernoulli")
    rs = []
    for ax in axs:
        for ln in ax.lines:
            y = np.asarray(ln.get_ydata(), float)
            if len(y) == len(mixes): rs += list(y)
    ymin, ymax = min(rs) / 1.25, max(rs) * 1.25
    for ax in axs: ax.set_ylim(ymin, ymax)
    ticks = [t for t in (0.25, 0.5, 1, 2, 4, 8) if ymin <= t <= ymax]
    axs[0].set_yticks(ticks); axs[0].set_yticklabels([f"{t:g}" for t in ticks])
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, handlelength=2.4, columnspacing=1.2)
    style.plain_log(*axs, which="y")
    style.check_min_type(fig)
    fig.savefig(out)
    print(load.dropped_note(root, "h2")); print(load.dropped_note(root, "h2r"))
    print(f"h2r (Louvain-recovered clusters) cells={len(rec)} NaN replications={int(rec.n_nan.sum())} G={sorted(rec.G.unique())} R={sorted(rec.R.unique())}")
    print(f"h2 cells={len(s)} NaN replications={int(s.n_nan.sum())} G={sorted(s.G.unique())} R={sorted(s.R.unique())}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
