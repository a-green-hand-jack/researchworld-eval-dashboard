"""Appendix figure (C6): coverage status of every method in every E3 cell, one column per cell, one row per method.
Reads experiment-repo's e3_cell_summary.csv and e3_coverage_counts.csv.  (a) Wald z interval, (b) Student-t interval (n-1 d.o.f.).
Status of a (method, cell): `valid` (lower 95% Wilson bound of the coverage >= 0.94, the file's `valid`); `unresolved` (not valid,
and the Wilson upper bound is still >= 0.94: the repetitions do not show coverage below 0.94); `below` (the Wilson upper bound
is < 0.94).  A cell is never called under-covering for a lower bound below 0.94 alone.  Blank: the method is not run there
(additive basis only on the census datasets; gradient boosting only on its 12 cells).
Valid counts per row are recomputed here and must equal e3_coverage_counts.csv (scope 'all')."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from common import *

ROWS = ["classical", "ppi", "ppipp", "ppipp_free", "stratppi", "stratppi_fixedw", "cross_spline", "pool_affine", "pool_quad", "pool_spline",
        "pool_iso", "pool_add", "pool_gbm", "tuned_spline"]
LABEL = {"classical": "labeled only", "ppi": "PPI", "ppipp": "PPI++ (shipped)", "ppipp_free": "PPI++, unclipped",
         "stratppi": "stratified PPI", "stratppi_fixedw": "stratified PPI, known weights", "cross_spline": "Cross-PPI, spline", "pool_affine": "AIPW, affine basis",
         "pool_quad": "pooled, quadratic", "pool_spline": "pooled, spline", "pool_iso": "pooled, isotonic",
         "pool_add": "pooled, additive", "pool_gbm": "pooled, boosting", "tuned_spline": "tuned $\\lambda$, spline"}
STATE = ["valid", "unresolved", "below"]
COL = [OI["sky"], OI["yellow"], OI["verm"]]
DS_LABEL = {"census_education": "census\neducation", "census_healthcare": "census\nhealthcare", "census_income": "census\nincome",
            "gene_expression": "gene\nexpression"}


def status(r):
    return 0 if r.valid == 1 else (1 if r.cov_hi >= 0.94 else 2)


def main():
    a = args(__doc__)
    style()
    d = e3_native(a.results)
    C = read(a.results, "e3_coverage_counts.csv", ["scope", "method", "layer", "cells", "valid"])
    cells = d[["dataset", "n", "N"]].drop_duplicates().sort_values(["dataset", "n", "N"]).reset_index(drop=True)
    key = {(r.dataset, r.n, r.N): i for i, r in cells.iterrows()}
    for m in ROWS:
        for ly in ("z", "t"):
            g = d[(d.method == m) & (d.layer == ly)]
            c = C[(C.method == m) & (C.layer == ly) & (C.scope == "all")]
            if len(c) != 1 or (int(c.valid.iloc[0]), int(c.cells.iloc[0])) != (int(g.valid.sum()), len(g)):
                sys.exit(f"e3_coverage_counts.csv disagrees with e3_cell_summary.csv for {m}, layer {ly}")
    fig, axes = plt.subplots(2, 1, figsize=(FULL_W, 4.6), sharex=True)
    cmap = ListedColormap(COL)
    nbelow = {}
    for ax, ly, title in zip(axes, ("z", "t"), ("(a) Wald $z$ interval", "(b) Student-$t$ interval")):
        M = np.full((len(ROWS), len(cells)), np.nan)
        for i, m in enumerate(ROWS):
            for _, r in d[(d.method == m) & (d.layer == ly)].iterrows():
                M[i, key[(r.dataset, r.n, r.N)]] = status(r)
        nbelow[ly] = int((M == 2).sum())
        ax.pcolormesh(np.ma.masked_invalid(M), cmap=cmap, vmin=-0.5, vmax=2.5, edgecolors="none")
        ax.set_ylim(len(ROWS), 0)
        ax.set_yticks(np.arange(len(ROWS)) + 0.5, [LABEL[m] for m in ROWS])
        ax.tick_params(axis="y", length=0)
        ax.set_xticks([])
        for b in np.flatnonzero(np.diff(pd.factorize(cells.dataset)[0])) + 1:
            ax.axvline(b, color="white", lw=1.2)
        for sp in ax.spines.values():
            sp.set_visible(True), sp.set_linewidth(0.4)
        ax.set_title(title, loc="left")
    pos = {ds: (g.index.min(), g.index.max() + 1) for ds, g in cells.groupby("dataset")}
    for ds, (lo, hi) in pos.items():
        axes[0].annotate(DS_LABEL.get(ds, ds), ((lo + hi) / 2, 0), xytext=(0, 14), textcoords="offset points", ha="center",
                         va="bottom", fontsize=TICK_PT, linespacing=0.95, annotation_clip=False)
    h = [Patch(color=COL[0], label="valid (Wilson lower bound $\\geq$ 0.94)"), Patch(color=COL[1], label="not valid, not shown below 0.94 (unresolved)"),
         Patch(color=COL[2], label="Wilson upper bound < 0.94"), Patch(facecolor="white", edgecolor="0.5", lw=0.4, label="method not run")]
    fig.legend(handles=h, loc="lower center", ncol=2, handlelength=1.0, columnspacing=1.2, labelspacing=0.2, borderaxespad=0.1)
    fig.tight_layout(pad=0.4, h_pad=0.8, rect=(0, 0.1, 1, 0.93))
    save(fig, a.out, "figa_coverage_map.pdf")
    write_caption(a.out, d, cells, nbelow)


def write_caption(out, d, cells, nbelow):
    n_ds = cells.dataset.nunique()
    Rs = sorted(d.R.unique())
    z = d[(d.layer == "z") & d.method.isin(ROWS)]
    low = sorted(Rs)[0]
    lowm = sorted(d[d.R == low].method.unique())
    lowR = (("the gradient-boosting methods run " if all("gbm" in m for m in lowm) else f"{', '.join(lowm)} run ") + f"{int(low)} repetitions" if len(Rs) > 1 else "the same in every cell")
    cnt = z.groupby("method").size()
    blank = "; ".join(f"{LABEL[m]} is run in {int(cnt.get(m, 0))} of {len(cells)} cells" for m in ROWS if cnt.get(m, 0) < len(cells))
    cap = (f"Coverage status of every method in every grid cell ({len(cells)} cells of {n_ds} datasets; within a dataset, cells are ordered by $n$, then $N$). "
           "Each column is a cell (dataset, $n$, $N$), each row a method; (a) Wald interval with normal quantile, (b) Student-$t$ quantile with $n-1$ degrees of freedom, the same for every method. "
           "Valid: the lower 95\\% Wilson bound of the empirical coverage over the repetitions is at least 94\\%. "
           "Not valid and unresolved: the lower bound is below 94\\% but the upper bound is not, so the repetitions do not show coverage below 94\\%. "
           "Stratified PPI: ten equal-mass strata of the predictions on the unlabeled rows (merged until each holds at least 5 labeled rows), PPI++ weight per stratum, "
           "stratum weights estimated as the unlabeled shares, with the delta-method term for that estimate in the variance; with known weights: the published variance of the same estimator, which leaves the noise of the weights out (reported, not a proposed method). "
           f"Wilson upper bound below 94\\%: {nbelow['z']} (method, cell) pairs in (a), {nbelow['t']} in (b). "
           f"Repetitions per cell: {' or '.join(str(int(r)) for r in Rs)} ({lowR}). "
           f"Blank: the method is not run there ({blank}). "
           "The per-cell values are in the per-case table of the delivered results.")
    open(os.path.join(out, "figa_coverage_map_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
