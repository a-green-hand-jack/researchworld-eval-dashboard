"""Recomputes the numbers quoted in the abstract, the introduction and Sections 6.5-6.7 from the released result files.
usage: python3 -I paper/check_numbers.py FIGDATA_DIR [FIXT_PAIRED_CSV]   (figdata/ of the code repository; results/fixT_paired.csv for Appendix F; exits 1 on a mismatch)"""
import sys, os
import pandas as pd

d = sys.argv[1]
L = lambda f: pd.read_csv(os.path.join(d, f))
fails = []


def check(name, got, want, tol=0.0):
    ok = abs(got - want) <= tol + 1e-9
    print(("ok   " if ok else "FAIL ") + f"{name}: {got:.4f} (text {want})")
    if not ok:
        fails.append(name)


c = L("curves.csv")
a = c[(c.matrix == "A1") & (c.target == "all") & (c.split == "random")]
r = a[a.metric == "rmse"]
at = lambda sel, inf, k: r[(r.selector == sel) & (r.inference == inf) & (r.k == k)]["mean"].iloc[0]
first = lambda sel: r[(r.selector == sel) & (r.inference == "fa") & (r["mean"] <= 0.5)].k.min()
check("A1 history-mean RMSE", at("greedyA", "mean", 3), 1.03, 0.005)
check("A1 A-optimal RMSE at k=3", at("greedyA", "fa", 3), 0.60, 0.005)
check("A1 random RMSE at k=3", at("random", "fa", 3), 0.701, 0.0005)
check("A1 k for RMSE 0.5, complement-error greedy", first("greedyAcomp"), 20)
check("A1 k for RMSE 0.5, random", first("random"), 60)
t = a[(a.metric == "top10") & (a.inference == "fa") & (a.selector == "greedyAcomp") & (a.k == 60)]["mean"].iloc[0]
check("A1 top-10 F1 at k=60", t, 0.74, 0.005)
p = L("paired.csv")
x = p[(p.matrix == "A1") & (p.k == 3) & (p.metric == "rel_mse") & p.comparison.str.contains("P1 greedyA vs random")]
check("A1 MSE gain over random at k=3 (%)", -100 * x["diff"].iloc[0], 28, 0.5)
h = L("h3_imputers_paired.csv")
check("A1 FA vs ExtraTrees at k=8 (%)", 100 * h[(h.matrix == "A1") & (h.k == 8) & (h.test == "FA vs ExtraTrees")].rel.iloc[0], 22, 0.5)
s = L("synthetic_grid.csv")
s["gap"] = (s.predicted_rmse - s.measured_rmse).abs() / s.measured_rmse
w = lambda f: 100 * (s[s.forecast == f].gap <= 0.10).mean()
check("synthetic cells within 10%, true parameters (%)", w("oracle"), 97, 0.5)
check("synthetic cells within 10%, plug-in (%)", w("naive"), 72, 0.5)
check("synthetic cells within 10%, finite-history (%)", w("fm"), 73, 0.5)
sh = L("shift.csv")
sh = sh[(sh.k == 3) & (sh.selector == "greedyA") & (sh.inference == "fa")]
cov = lambda m, sp: sh[(sh.matrix == m) & (sh.split == sp)].coverage.iloc[0]
check("A2 temporal coverage", cov("A2", "temporal"), 0.76, 0.005)
check("A1 temporal coverage", cov("A1", "temporal"), 0.80, 0.005)
check("A1 family coverage", cov("A1", "family"), 0.85, 0.005)
llm = sh[sh.matrix.isin(["OLMB40", "HELMMMLU", "HELMLITE", "OLMB6"])]
check("LLM matrices, largest |coverage - nominal| at k=3", (llm.coverage - llm.nominal).abs().max(), 0.07, 0.007)
k = L("kstar.csv")
k = k[(k.metric == "rmse_over_meanpred") & (k.rule == "empirical") & (k["matrix/scenario"] != "synthetic")]
ks = lambda m, tol: k[(k["matrix/scenario"].str.split("|").str[0] == m) & (k.tol == tol)].kstar.iloc[0]
for m, want in [("A1", 15), ("A2", 5), ("OLMB40", 8), ("HELMMMLU", 2)]:
    check(f"k* at 0.5, {m}", ks(m, 0.5), want)
check("largest k* at 0.7 over real matrices", max(ks(m, 0.7) for m in k["matrix/scenario"].str.split("|").str[0].unique()), 3)
rc = L("real_conditions.csv").set_index("matrix").latent_var_frac
check("smallest latent share h over real matrices", rc.min(), 0.75, 0.005)
check("largest latent share h over real matrices", rc.max(), 0.89, 0.005)
pb = L("primary_B.csv")
for t, kk, want in [("P1 greedyA vs random", 3, 22), ("P1 greedyA vs random", 8, 2), ("P1 greedyA vs random", 20, -14),
                    ("P7 greedyAcomp vs random", 20, 15)]:
    check(f"B, {t} k={kk}, gain (%)", -100 * pb[(pb.test == t) & (pb.k == kk)].rel.iloc[0], want, 0.5)
check("B, A-optimal vs random k=8, Holm p", pb[(pb.test == "P1 greedyA vs random") & (pb.k == 8)].p_holm.iloc[0], 0.93, 0.005)
if len(sys.argv) > 2:
    f = pd.read_csv(sys.argv[2])
    rel = lambda c, m, kk: -100 * f[(f.comparison == c) & (f.matrix == m) & (f.k == kk)].rel.iloc[0]
    A = "greedyA+fa vs random+fa"
    for m, kk, want in [("A1", 3, 30), ("A1", 20, 9), ("A1", 60, 1), ("A2", 3, 28), ("A2", 12, 6)]:
        check(f"fixed target, A-optimal vs random, {m} k={kk} (%)", rel(A, m, kk), want, 0.5)
    for m in ("A1", "A2"):
        check(f"fixed target, A-optimal beats random at every k, {m}", float((f[(f.comparison == A) & (f.matrix == m)].hi < 0).all()), 1)
        g = -100 * f[(f.comparison == "greedyAcomp+fa vs random+fa") & (f.matrix == m)].rel
        check(f"fixed target, complement-error greedy, {m}, smallest gain (%)", g.min(), {"A1": 1, "A2": 4}[m], 0.5)
        check(f"fixed target, complement-error greedy, {m}, largest gain (%)", g.max(), {"A1": 29, "A2": 31}[m], 0.5)
    for c, kk, want in [("pivqr", 8, 41), ("leverage", 5, 89), ("central", 12, 10)]:
        check(f"fixed target A1, {c} vs random at k={kk} (%)", -rel(f"{c}+fa vs random+fa", "A1", kk), want, 0.5)
sys.exit(1 if fails else 0)
