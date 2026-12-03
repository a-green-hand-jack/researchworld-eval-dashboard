"""Tab A5 (appendix, C2): the full selection x inference grid, every arm of curve.csv, at k = 3, 10, 24.

Reads results/curve.csv (split family, random20 targets, per-benchmark, z units) and the floor F_hist from kstar.csv.
Cell: mean error / F_hist (95% family-clustered bootstrap CI / F_hist). Rows: inference arm, then selection arm; none left out,
including the OLS-on-factors arms that Fig 4 omits (unstable near k ~ r+1). Writes tab5_factorial.tex (block60) and
tab5_factorial_helm.tex (HELM-MMLU).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
cur = common.load(a.results, "curve.csv")
ks = common.load(a.results, "kstar.csv")
prelim = common.require_final(a.results, ["curve.csv", "kstar.csv"], a.preliminary)
KS = [3, 10, 24]
INF = [("colmean", "column mean"), ("offset", "mean + offset"), ("ridge", "ridge on $S$"), ("softimp", "Soft-Impute"), ("ppca", "PPCA"),
       ("olsfac", "OLS on factors"), ("olsfac_free", "OLS on factors, free rank")]
SEL = [("random", "random"), ("greedyA", "greedy A"), ("highvar", "high-variance"), ("qr", "pivoted QR"), ("wrapper", "wrapper greedy")]
os.makedirs(a.outdir, exist_ok=True)
for m, suf in (("block60", ""), ("helm_mmlu", "_helm")):
    d = cur[(cur.matrix == m) & (cur.split == "family") & (cur.metric == "per_bench") & (cur.units == "z") & (cur.target_set == "random20")]
    F = float(ks[(ks.matrix == m) & (ks.split == "family") & (ks.target_set == "random20") & (ks.metric == "per_bench")
                 & (ks.floor_type == "F_hist")].floor.iloc[0])
    L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{ll" + "c" * len(KS) + "}", r"\toprule",
         r"Inference & Selection & " + " & ".join(f"$k={k}$" for k in KS) + r" \\"]
    for inf, il in INF:
        L.append(r"\midrule")
        for n, (sel, sl) in enumerate(SEL):
            r = d[(d.inference == inf) & (d.selection == sel)]
            if r.empty:
                continue
            cells = []
            for k in KS:
                x = r[r.k == k]
                cells.append("--" if x.empty else f"{x.err_mean.iloc[0] / F:.2f} ({x.ci_lo.iloc[0] / F:.2f},{x.ci_hi.iloc[0] / F:.2f})")
            if inf == "colmean":    # ignores S: every selection gives the same numbers
                L.append(f"{il} & any $S$ & " + " & ".join(cells) + r" \\")
                break
            L.append(f"{il if n == 0 else ''} & {sl} & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    open(os.path.join(a.outdir, f"tab5_factorial{suf}.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
    open(os.path.join(a.outdir, f"tab5_factorial{suf}.md"), "w").write(
        f"Tab A5 proposed caption ({m}): Mean error divided by the history floor F_hist = {F:.3f} (z units squared) for every selection x inference arm, family-held-out, "
        "random 20% targets, with 95% family-clustered bootstrap CIs; random selection is the mean over 10 draws. At k = pool size all selections coincide.\n")
common.provenance(a.results, a.outdir, "tab5_factorial", ["curve.csv", "kstar.csv"])
