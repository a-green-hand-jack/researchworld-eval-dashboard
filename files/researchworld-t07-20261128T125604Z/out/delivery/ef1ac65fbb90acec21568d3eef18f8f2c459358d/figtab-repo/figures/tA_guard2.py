"""Appendix table A-T: exploratory guard D2, pooled MSE ratio to uniform sampling at the total budget k. usage: tA_guard2.py RESULTS_DIR OUT.tex
From guard2_pooled.csv and guard3_pooled.csv (guard D3: the pre-test is a half of the unbiased branch's own k-item coreset, so only the Lasso branch pays k/2 extra items; D3 is ratioed to SRS at k, favouring it, and to SRS at the budget spent k + k/2, conservative) (random-effects pool over benchmarks, bootstrap CI over targets; splits random / top / family / size, 13 / 13 / 7 / 7 benchmarks).
Rows: P-a (always Neyman + ridge difference at k), Lasso (always, at k), guard D2 (a pre-test of k/2 items on the coreset's plain estimate chooses Lasso or the
unbiased cell, which gets the other k/2: total budget k), and the oracle that picks Lasso inside the sources' accuracy range and P-a outside, from the target's full row
(analysis-only, not a method)."""
import sys, pathlib
import pandas as pd

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
g = pd.concat([pd.read_csv(res / "guard2_pooled.csv"), pd.read_csv(res / "guard3_pooled.csv")]).drop_duplicates(["method", "group", "k"]).set_index(["method", "group", "k"])
SPL = ["random", "top", "family", "size"]
ROWS = [("ney/ridge-diff", "P-a Neyman + ridge"), ("pub/lasso", "Lasso (always)"), ("ney/g2", "guard D2 (pre-test $k/2$)"),
        ("ney/g3", "guard D3, SRS at $k$"),
        ("ney/g3 (ratio to SRS at k + k//2)", "guard D3, SRS at $1.5k$"),
        ("oracle (lasso inside range, ridge-diff elsewhere)", "oracle (target's row)$^\\ddagger$")]


def cell(m, s, k):
    r = g.loc[(m, s, k)]
    return f"{r.ratio:.2f} [{r.ratio_lo:.2f},{r.ratio_hi:.2f}]".replace("[0.", "[.").replace(",0.", ",.")


t = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{2pt}", "\\begin{tabular}{@{}l" + "c" * len(SPL) + "@{}}", "\\toprule",
     "method & " + " & ".join(SPL) + " \\\\"]
for k in (50, 100):
    t += ["\\midrule", f"\\multicolumn{{{1 + len(SPL)}}}{{@{{}}l}}{{$k={k}$}} \\\\"]
    for m, n in ROWS:
        t.append(n + " & " + " & ".join(cell(m, s, k) for s in SPL) + " \\\\")
t += ["\\bottomrule", "\\end{tabular}", "\\endgroup"]
pathlib.Path(out).write_text("\n".join(t) + "\n")
