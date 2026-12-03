"""Appendix table: every non-atom quantile cell of E8 with the baseline's coverage beside the ratio (the ratio is to the
PPI++ mean rule on 1{Y<=theta}, whose coverage is shown beside it).
From coverage_secondary.csv. Columns: coverage of the isotonic interval, the PPI++ baseline and the classical interval; the isotonic
paired width ratio to PPI++ (with its paired CI) and the ratio of mean widths isotonic/classical (the classical ratio is unpaired);
status = ranked (isotonic MC CI contains .95, not finite-pop demo), under/over (MC CI excludes .95), fp demo (shown, not ranked).
A ratio carries $^\\ast$ where the PPI++ MC interval lies entirely above the isotonic one (the rule over-covers). The matched ratio is the
ratio of the two intervals' widths each read at the multiplier that gives it coverage .95 of the pool quantile on the same draws
(matched_ratio_vs_ppipp, with its bootstrap CI over draws; experiment-repo f224329, matched on the coverage of the delivered interval,
replacing the first, point-test-matched columns of cfdae0c); it is computed for all 24 non-atom cells that have one per data set pair, including the
finite-population cells (the '--' branch below is kept only as a guard).
Writes tabA_quantiles.tex (a tabular only). Usage: python3 make_tabA_quantiles.py [results_dir] [out.tex]"""
import os, sys
import pandas as pd
import style as S

here = os.path.dirname(os.path.abspath(__file__))
rd = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tabA_quantiles.tex")
NAME = {"gene_expression": "gene expression", "census_income": "census income"}
d = pd.read_csv(os.path.join(rd, "coverage_secondary.csv"))
d = d[d.estimand.str.startswith("quantile_") & ~d.atom_flag.fillna(False).astype(bool) & d.interval_type.isin(["wald", "inversion"])]
d = d.drop_duplicates(["dataset", "estimand", "method", "n", "N"])
assert (d.n_draws == 4000).all()
def c(x): return f"{100 * x:.1f}"
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{2.5pt}", r"\begin{tabular}{@{}llrrccccccl@{}}", r"\toprule",
     r" & & & & \multicolumn{3}{c}{coverage (\%)} & \multicolumn{3}{c}{width ratio of isotonic to} & \\", r"\cmidrule(lr){5-7}\cmidrule(lr){8-10}",
     r"Data & $\tau$ & $N/n$ & $n$ & iso. & PPI++ & class. & PPI++ & PPI++, matched & class. & status \\", r"\midrule"]
stats = {"ranked": 0, "up": 0, "matched": 0}
first = True
for (ds, est), g in d.groupby(["dataset", "estimand"], sort=False):
    tau = float(est.split("_")[1])
    if not first: L.append(r"\addlinespace[1pt]")
    first = False
    lab = f"{NAME[ds]} & {tau:g}".replace(" 0.", " .")
    for r in (10, 1):
        for n in (100, 300, 1000):
            s = g[(g.n == n) & (g.N_over_n == r)]
            if s.empty: continue
            i, p, k = (s[s.method == m].iloc[0] for m in ("isotonic_xfit", "ppipp", "classical"))
            fp = bool(i.fp_demo) if pd.notna(i.fp_demo) else False
            ok = bool(S.covers(i.coverage_lo, i.coverage_hi))
            status = "fp demo" if fp else ("ranked" if ok else ("under" if i.coverage_hi < S.NOMINAL else "over"))
            up = p.coverage_lo > i.coverage_hi
            stats["ranked"] += status == "ranked"; stats["up"] += bool(up)
            ratio = f"{i.width_ratio_vs_ppipp:.3f}$^\\ast$" if up else f"{i.width_ratio_vs_ppipp:.3f}"
            ratio = f"{ratio}\\,[{i.width_ratio_lo:.3f}, {i.width_ratio_hi:.3f}]".replace("0.", ".")
            if pd.notna(i.matched_ratio_vs_ppipp):
                assert not i.matched_cannot_match and i.matched_n_draws == 4000
                mr = f"{i.matched_ratio_vs_ppipp:.3f}\\,[{i.matched_ratio_vs_ppipp_lo:.3f}, {i.matched_ratio_vs_ppipp_hi:.3f}]".replace("0.", ".")
                stats["matched"] += 1
            else:
                assert fp, (ds, est, n, r)
                mr = "--"
            L.append(f"{lab} & {r} & {n} & {c(i.coverage)} & {c(p.coverage)} & {c(k.coverage)} & {ratio} & {mr} & {i.mean_width / k.mean_width:.3f} & {status} \\\\".replace("& 0.", "& ."))
            lab = " & "
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
print("wrote", out, stats)
