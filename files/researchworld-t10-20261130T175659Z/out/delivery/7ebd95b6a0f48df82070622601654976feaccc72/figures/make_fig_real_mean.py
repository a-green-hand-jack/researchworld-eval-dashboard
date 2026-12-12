"""Main-text real-pool figure for the mean (paper-repo#15 review M2): coverage and width of the cross-fitted isotonic
estimator against PPI++ (ppi-python) on the real pools, f-only information, Wald intervals, 4000 draws per cell,
every non-finite-population cell (fp_demo False) over n in {30,50,100,300,1000} and N/n in {1,3,10,100}.
Left: coverage of PPI++ (blue squares) and of the isotonic estimator (vermilion circles) in each cell, joined by a grey line;
filled = the cell's MC coverage interval contains 0.95, open = it excludes 0.95; band = MC interval of a 0.95 coverage with 4000 draws.
Right: paired width ratio isotonic / PPI++ per cell, marker shape = pool; same filled/open rule (for the isotonic estimator); grey band = +-2% margin.
Reads code/results/coverage_width.csv; writes fig_real_mean.pdf. Prints the counts the caption quotes."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig_real_mean.pdf")

c = pd.read_csv(os.path.join(res, "coverage_width.csv"))
c = c[(c.experiment == "E3") & (c.interval_type == "wald") & (c.info_set == "f") & ~c.fp_demo.fillna(False).astype(bool)]
assert (c.n_draws == 4000).all()
key = ["dataset", "n", "N_over_n"]
iso = c[c.method == "isotonic_xfit"].set_index(key).sort_index()
pp = c[c.method == "ppipp"].set_index(key).sort_index()
assert iso.index.equals(pp.index)
iso["ok"] = S.covers(iso.coverage_lo, iso.coverage_hi).values
pp["ok"] = S.covers(pp.coverage_lo, pp.coverage_hi).values
iso = iso.reset_index(); pp = pp.reset_index()

POOLS = {"alphafold": ("AlphaFold", "o"), "census_education": ("census education", "s"), "census_healthcare": ("census healthcare", "^"),
         "census_income": ("census income", "v"), "forest": ("forest", "D"), "galaxies": ("galaxies", "P"),
         "gene_expression": ("gene expression", "X"), "plankton": ("plankton", "<")}
assert set(iso.dataset) == set(POOLS)
ISO, PP = S.look("isotonic_xfit"), S.look("ppipp")
NS = [30, 50, 100, 300, 1000]
JIT = {1: -0.045, 3: -0.015, 10: 0.015, 100: 0.045}   # log10 offset by N/n so cells of one n do not overprint

figsize = S.apply(S.TEXT_WIDTH, ratio=0.395)
matplotlib.rcParams["savefig.bbox"] = "standard"   # keep the page exactly text width
fig, (a, b) = plt.subplots(1, 2, figsize=figsize)
fig.subplots_adjust(left=0.085, right=0.995, top=0.93, bottom=0.415, wspace=0.27)

# --- (a) coverage
mc = 1.96 * np.sqrt(S.NOMINAL * (1 - S.NOMINAL) / 4000)
a.axhspan(S.NOMINAL - mc, S.NOMINAL + mc, color="#BBBBBB", alpha=0.35, lw=0, zorder=0)
S.nominal_decor(a)
dx = 0.035
for (i, p) in zip(iso.itertuples(), pp.itertuples()):
    x = i.n * 10 ** JIT[i.N_over_n]
    a.plot([x * 10 ** -dx, x * 10 ** dx], [p.coverage, i.coverage], color="#999999", lw=0.4, alpha=0.7, zorder=1)
    for r, xx, k, mk in ((p, x * 10 ** -dx, PP, PP["marker"]), (i, x * 10 ** dx, ISO, POOLS[i.dataset][1])):
        a.plot(xx, r.coverage, marker=mk, ms=2.8 if k is PP else 3.2, mew=0.6, mec=k["color"], mfc=k["color"] if r.ok else "white", ls="none", zorder=3)
a.set_xscale("log"); a.set_xlim(24, 1350)
a.set_ylim(0.795, 0.975)
a.set_xticks(NS); a.set_xticklabels([str(n) for n in NS]); a.minorticks_off()
a.set_xlabel("labeled $n$"); a.set_ylabel("coverage of nominal 95%")
a.text(-0.17, 1.02, "(a)", transform=a.transAxes, fontweight="bold")

# --- (b) width ratio
S.ratio_axis_decor(b)
for r in iso.itertuples():
    mk = POOLS[r.dataset][1]
    b.plot(r.n * 10 ** JIT[r.N_over_n], r.width_ratio_vs_ppipp, marker=mk, ms=3.2, mew=0.7, mec=ISO["color"],
           mfc=ISO["color"] if r.ok else "white", ls="none", zorder=3)
b.set_xscale("log"); b.set_xlim(24, 1350)
b.set_ylim(0.93, 1.16)
b.set_xticks(NS); b.set_xticklabels([str(n) for n in NS]); b.minorticks_off()
b.set_xlabel("labeled $n$"); b.set_ylabel("width ratio vs PPI++")
b.text(0.97, 0.08, "no cell below 1", transform=b.transAxes, ha="right", va="center")
b.text(-0.17, 1.02, "(b)", transform=b.transAxes, fontweight="bold")

h = [Line2D([], [], marker=PP["marker"], ls="", color=PP["color"], ms=3.5, label="PPI++"),
     Line2D([], [], marker="o", ls="", color=ISO["color"], ms=3.5, label="cross-fit. isotonic (shape: pool)"),
     Line2D([], [], marker="o", ls="", color="#444444", mfc="#444444", ms=3.5, label="filled: covers"),
     Line2D([], [], marker="o", ls="", color="#444444", mfc="white", ms=3.5, label="open: coverage excludes 0.95")]
hp = [Line2D([], [], marker=m, ls="", color=ISO["color"], ms=3.5, label=l) for l, m in POOLS.values()]
fig.legend(handles=h, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.135), columnspacing=1.0, handletextpad=0.2, borderaxespad=0)
fig.legend(handles=hp, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.0), columnspacing=2.2, handletextpad=0.2, borderaxespad=0)
S.check_min_font(fig)
fig.savefig(out)
print("wrote", out)

# --- counts the caption quotes
print("cells", len(iso), "pools", iso.dataset.nunique(), "per n", iso.groupby("n").size().to_dict())
print("iso covers", int(iso.ok.sum()), iso.groupby("n").ok.sum().to_dict(), " ppipp covers", int(pp.ok.sum()), pp.groupby("n").ok.sum().to_dict())
print("both cover", int((iso.ok & pp.ok).sum()), " iso covers & ppipp not", int((iso.ok & ~pp.ok).sum()), " ppipp covers & iso not", int((~iso.ok & pp.ok).sum()))
r = iso.width_ratio_vs_ppipp
print("ratio min/max over all cells %.4f %.4f ; over covering cells %.4f %.4f ; cells with ratio<1: %d (covering %d)" % (
    r.min(), r.max(), r[iso.ok].min(), r[iso.ok].max(), int((r < 1).sum()), int(((r < 1) & iso.ok).sum())))
print("verdicts of covering cells", iso[iso.ok].verdict.value_counts().to_dict())
print("n=30 min coverage per pool (iso):", iso[iso.n == 30].groupby("dataset").coverage.min().round(3).to_dict())
print("n=30 min coverage per pool (ppipp):", pp[pp.n == 30].groupby("dataset").coverage.min().round(3).to_dict())
print("MC half-width of 0.95 with 4000 draws: %.4f" % mc)
