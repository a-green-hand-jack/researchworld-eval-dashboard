"""Table 2 (C5, C6): finite-sample validity and width, methods x (counts over the grid | two example cells).
Reads experiment-repo's e3_cell_summary.csv (scripts/summarize_e3.py) and e3_coverage_counts.csv.
Left block: for each method and interval layer (z = Wald, normal quantile; t = Student-t quantile, n-1 d.o.f., same for
every method), the number of grid cells whose coverage is valid (lower 95% Wilson bound >= 94%) out of the cells the
method is run in, for n <= 100 and for all cells.  The counts are recomputed here from the per-cell rows and must equal
the counts file.  Right block: coverage (%) and the paired width ratio to the shipped PPI++ at the cells given as
dataset:n:N:layer on the command line; a width ratio without `width_claim_ok` (the method's or PPI++'s coverage not valid)
is printed in parentheses with a dagger and is not a width claim.  The known-g oracle row (a floor, not a method) has no
count and carries an asterisk.
Writes tables/table2_finite_sample.tex and tables/table2_caption.txt (caption stub generated from the rows)."""
import os
from common import *
from table1_audit import esc

DEFAULT_CELLS = "census_income:1000:30000:z,census_income:100:300:t"
LABEL = {"classical": "labeled only", "ppi": "PPI", "ppipp": "PPI++ (shipped)", "ppipp_free": "PPI++, unclipped",
         "stratppi": "stratified PPI", "cross_spline": "Cross-PPI, spline", "pool_affine": "AIPW, affine basis",
         "pool_quad": "pooled, quadratic", "pool_spline": "pooled, spline", "pool_iso": "pooled, isotonic",
         "pool_add": "pooled, additive", "tuned_spline": "tuned $\\lambda$, spline",
         "oracle_spline": "known-$g$ floor$^{\\ast}$"}
ROWS = ["classical", "ppi", "ppipp", "ppipp_free", "stratppi", "cross_spline", "pool_affine", "pool_quad", "pool_spline",
        "pool_iso", "pool_add", "tuned_spline", "oracle_spline"]
# column groups of the left block: (scope of the counts file, Y type of the dataset, header); Y type from e2_audit.csv `Y_binary`
SCOPES = [("n<=100", "bin", r"$n\le 100$, binary $Y$"), ("n<=100", "cont", r"$n\le 100$, continuous $Y$"), ("all", None, "all cells")]


def counts(d, C, rows):
    """valid / cells per (method, layer, scope, Y type), recomputed from the per-cell rows; the totals are checked against the
    counts file and the two Y types must add up to the n <= 100 total."""
    out = {}
    for m in rows:
        if m not in set(C.method):  # known-g floors are not methods: no validity count
            continue
        for ly in ("z", "t"):
            g = d[(d.method == m) & (d.layer == ly)]
            for sc, ytype, _ in SCOPES:
                h = g[g.n <= 100] if sc == "n<=100" else g
                if ytype:
                    h = h[h.ybin == (ytype == "bin")]
                if h.empty:
                    continue
                out[(m, ly, sc, ytype)] = (int(h.valid.sum()), len(h))
            for sc in ("n<=100", "all"):
                h = g[g.n <= 100] if sc == "n<=100" else g
                c = C[(C.method == m) & (C.layer == ly) & (C.scope == sc)]
                if len(c) != 1 or (int(c.valid.iloc[0]), int(c.cells.iloc[0])) != (int(h.valid.sum()), len(h)):
                    sys.exit(f"e3_coverage_counts.csv disagrees with e3_cell_summary.csv for {m}, layer {ly}, scope {sc}")
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cells", default=DEFAULT_CELLS)
    ap.add_argument("--rows", default=",".join(ROWS))
    a = ap.parse_args()
    d = e3_native(a.results)
    C = read(a.results, "e3_coverage_counts.csv", ["scope", "method", "layer", "cells", "valid", "expected_invalid_if_nominal_0p95"])
    Y = read(a.results, "e2_audit.csv", ["dataset", "Y_binary"]).groupby("dataset").Y_binary.agg(lambda x: bool(x.iloc[0]))
    if set(d.dataset) - set(Y.index):
        sys.exit(f"no Y type in e2_audit.csv for {sorted(set(d.dataset) - set(Y.index))}")
    d["ybin"] = d.dataset.map(Y).astype(bool)
    cells = [tuple(c.split(":")) for c in a.cells.split(",")]
    cells = [(ds, int(n), int(N), ly) for ds, n, N, ly in cells]
    have = set(zip(d.dataset, d.n, d.N, d.layer))
    absent = [c for c in cells if c not in have]
    if absent:
        sys.exit(f"cells not in the result file: {absent}")
    rows = [m for m in a.rows.split(",") if m in set(d.method)]
    cnt = counts(d, C, rows)
    nc = len(cells)
    colspec = "@{}l" + "r" * (2 * len(SCOPES)) + "rr" * nc + "@{}"
    ns = 2 * len(SCOPES)
    mc = lambda k, t: rf"\multicolumn{{{k}}}{{c}}{{{t}}}"
    L = [r"{\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{" + colspec + "}", r"\toprule",
         " & ".join([""] + [mc(ns, "valid cells / cells")] + [mc(2, esc(c[0])) for c in cells]) + r" \\",
         rf"\cmidrule(lr){{2-{1 + ns}}}" + "".join(rf"\cmidrule(lr){{{2 + ns + 2 * i}-{3 + ns + 2 * i}}}" for i in range(nc)),
         " & ".join([""] + [mc(4, r"$n\le 100$"), mc(2, "all cells")] + [mc(2, rf"{c[1]}/{c[2]}, ${c[3]}$") for c in cells]) + r" \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-7}",
         " & ".join([""] + [mc(2, "binary $Y$"), mc(2, "continuous $Y$"), ""] + [""] * nc) + r" \\",
         r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}"]
    L.append(" & ".join(["Method"] + ["$z$", "$t$"] * len(SCOPES) + ["cov.\\ (\\%)", "width"] * nc) + r" \\")
    L.append(r"\midrule")
    ndag = 0
    for m in rows:
        row = [LABEL.get(m, esc(m))]
        for sc, yt, _ in SCOPES:
            for ly in ("z", "t"):
                v = cnt.get((m, ly, sc, yt))
                row.append(f"{v[0]}/{v[1]}" if v else "--")
        for ds, n, N, ly in cells:
            g = d[(d.dataset == ds) & (d.n == n) & (d.N == N) & (d.layer == ly) & (d.method == m)]
            if g.empty:
                row += ["--", "--"]
                continue
            r = g.iloc[0]
            w = f"{r.width_ratio_vs_ppipp:.3f}"
            if bool(r.width_claim_ok):
                row += [f"{100 * r.coverage:.1f}", w]
            else:
                ndag += 1
                row += [f"{100 * r.coverage:.1f}", f"({w})$^{{\\dagger}}$"]
        L.append(" & ".join(row) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}}"]
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, "table2_finite_sample.tex")
    open(p, "w").write("\n".join(L) + "\n")
    print("wrote", p, f"({len(rows)} rows, {nc} example cells)")

    sub = d[(d.method == "ppipp") & (d.layer == "z")]
    sub = sub.assign(small=sub.n <= 100)
    nb, nc_ = int((sub.small & sub.ybin).sum()), int((sub.small & ~sub.ybin).sum())
    ncell = {"n<=100": int(sub.small.sum()), "all": len(sub)}
    exp = {sc: C[(C.scope == sc) & (C.method == "ppipp") & (C.layer == "z")].expected_invalid_if_nominal_0p95.iloc[0] for sc in ncell}
    ytxt = ", ".join(f"{d[d.ybin == v].dataset.nunique()} datasets with {lab} $Y$ ({', '.join(esc(x) for x in sorted(set(d[d.ybin == v].dataset)))})" for v, lab in ((True, "binary"), (False, "continuous")))
    v = lambda m, sc, yt: cnt.get((m, "z", sc, yt))
    pair = lambda m: f"{v(m, 'n<=100', 'bin')[0]} of {v(m, 'n<=100', 'bin')[1]} binary-$Y$ and {v(m, 'n<=100', 'cont')[0]} of {v(m, 'n<=100', 'cont')[1]} continuous-$Y$ cells"
    shr = (f"At $n\\le 100$ with the $z$ interval the shipped PPI++ is valid in {pair('ppipp')}; labeled only in {pair('classical')}; PPI ($\\lambda=1$) in {pair('ppi')}. ")
    Rs = sorted({int(r) for c in cells for r in d[(d.dataset == c[0]) & (d.n == c[1]) & (d.N == c[2])].R})
    cap = ("Finite-sample validity and width. Left: the number of grid cells (dataset, $n$, $N$) in which the method's 95\\% interval has valid coverage, "
           "i.e. the lower Wilson bound of the empirical coverage over the repetitions is at least 94\\%, out of the cells the method was run in "
           f"({ncell['n<=100']} cells with $n\\le 100$, of which {nb} on binary and {nc_} on continuous $Y$; {ncell['all']} cells in all for the methods without a learner restriction; additive-basis rows run only on the "
           f"datasets with covariates; the {ytxt}); $z$: Wald interval with normal quantile, $t$: Student-$t$ quantile with $n-1$ degrees of freedom, the same layer "
           f"for every method. If every method had exactly 95\\% coverage, about {exp['n<=100']:.1f} of the {ncell['n<=100']} cells with $n\\le 100$ "
           f"and {exp['all']:.1f} of the {ncell['all']} cells would be invalid by chance. " + shr + "Right: coverage and the mean over "
           f"{' / '.join(str(x) for x in Rs)} repetitions of the interval width divided by the shipped PPI++ width on the same draw, at "
           "the cells named in the header (chosen for illustration, not by a rule on the results: the headline cell of \\texttt{census\\_income} and a small-$n$ cell of the same dataset). "
           "Pooled rows: cross-fitted learner ($K=5$), $\\lambda=N/(n+N)$; Cross-PPI form: $\\lambda=1$; tuned: PPI++ weight. "
           "Stratified PPI: ten equal-mass strata of the predictions on the unlabeled rows (merged until each holds at least 5 labeled rows), PPI++ weight per stratum, "
           "stratum weights estimated as the unlabeled shares, with the delta-method term for that estimate in the variance; the published form with known weights is in the appendix coverage map. "
           f"$^\\dagger$: no width claim, because the coverage of the method or of PPI++ in that cell is not valid ({ndag} entries). "
           "$^{\\ast}$: uses the regression function fitted on the whole pool, a floor and not a feasible method, so it has no validity count.")
    open(os.path.join(a.out, "table2_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
