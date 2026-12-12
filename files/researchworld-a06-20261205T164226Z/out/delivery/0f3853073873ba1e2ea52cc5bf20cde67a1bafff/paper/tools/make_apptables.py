"""Writes paper/apptables/*.tex: appendix tables whose every cell is a \\num{Macro} defined by make_numbers.py (no value typed here).
usage: python3 paper/tools/make_apptables.py   (after make_numbers.py)"""
import os
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "apptables"); os.makedirs(OUT, exist_ok=True)
N = lambda m: "\\num{%s}" % m
def write(name, lines):
    open(os.path.join(OUT, name + ".tex"), "w").write("\n".join(lines) + "\n")

PN = {"naive": "naive", "maxt": "max-t", "akm_hybrid": "AKM hybrid", "akmhybrid": "AKM hybrid", "holdout": "holdout", "crossfit": "cross-fit"}
PAIR = {16: (4, 16), 64: (8, 64)}

# 1. tuned vs untuned over pools, n = 200, both budget pairs
L = ["\\begin{tabular}{@{}llrrrrrr@{}}", "\\toprule",
     " & & \\multicolumn{2}{c}{difference A$-$B (pt)} & \\multicolumn{2}{c}{naive report} & \\multicolumn{2}{c}{holdout report}\\\\",
     "\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\\cmidrule(lr){7-8}",
     "pool & $(K_{\\text{small}},K_{\\text{big}})$ & reported & fresh & claim (\\%) & false (\\%) & claim (\\%) & false (\\%)\\\\", "\\midrule"]
for pool in ("A", "B", "C", "A0", "B0"):
    for Kb in (16, 64):
        b = f"TU{pool}NN200Kb{Kb}"; h = f"TU{pool}HN200Kb{Kb}"
        L.append(f"{pool} & $({PAIR[Kb][0]},{PAIR[Kb][1]})$ & {N('Rep'+b)} & {N('True'+b)} & {N('Claim'+b)} & {N('FGC'+b)} & {N('Claim'+h)} & {N('FGC'+h)}\\\\")
    if pool != "B0": L.append("\\addlinespace")
L += ["\\bottomrule", "\\end{tabular}"]
write("app_conc_pools", L)

# 2. the four comparisons on pool C, n = 200
COMP = [("TU", "tuned (random, $K_{\\text{big}}$) vs.\\ untuned"), ("TS", "tuned (random, $K_{\\text{small}}$) vs.\\ untuned"),
        ("UB", "random $K_{\\text{big}}$ vs.\\ random $K_{\\text{small}}$"), ("OS", "halving vs.\\ random, both $K_{\\text{big}}$")]
L = ["\\begin{tabular}{@{}llrrrrrr@{}}", "\\toprule",
     " & & \\multicolumn{2}{c}{difference A$-$B (pt)} & \\multicolumn{2}{c}{naive report} & \\multicolumn{2}{c}{holdout report}\\\\",
     "\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\\cmidrule(lr){7-8}",
     "comparison & $(K_{\\text{small}},K_{\\text{big}})$ & reported & fresh & claim (\\%) & false (\\%) & claim (\\%) & false (\\%)\\\\", "\\midrule"]
for cd, lab in COMP:
    for Kb in (16, 64):
        b = f"{cd}CNN200Kb{Kb}"; h = f"{cd}CHN200Kb{Kb}"
        L.append(f"{lab} & $({PAIR[Kb][0]},{PAIR[Kb][1]})$ & {N('Rep'+b)} & {N('True'+b)} & {N('Claim'+b)} & {N('FGC'+b)} & {N('Claim'+h)} & {N('FGC'+h)}\\\\")
    L.append("\\addlinespace")
L[-1:] = ["\\bottomrule", "\\end{tabular}"]
write("app_conc_comp", L)

# 3. coverage of pool C by K and by n
PR = ["naive", "maxt", "akm_hybrid", "holdout", "crossfit"]
KS, NS = [2, 4, 8, 16, 32, 64], [50, 100, 200, 400, 800]
L = ["\\begin{tabular}{@{}l" + "r" * len(KS) + "@{\\hspace{1.5em}}" + "r" * len(NS) + "@{}}", "\\toprule",
     " & \\multicolumn{%d}{c}{by $K$ (mean over $n$)} & \\multicolumn{%d}{c}{by $n$ (mean over $K$)}\\\\" % (len(KS), len(NS)),
     "\\cmidrule(lr){2-%d}\\cmidrule(lr){%d-%d}" % (1 + len(KS), 2 + len(KS), 1 + len(KS) + len(NS)),
     "report & " + " & ".join(map(str, KS)) + " & " + " & ".join(map(str, NS)) + "\\\\", "\\midrule"]
for P in PR:
    pk = P.replace("_", "")
    L.append(PN[P] + " & " + " & ".join(N(f"CovCK{pk}{K}") for K in KS) + " & " + " & ".join(N(f"CovCN{pk}{n}") for n in NS) + "\\\\")
L += ["\\bottomrule", "\\end{tabular}"]
write("app_cov_KN", L)

# 4. headline cells at alpha 0.05 and 0.10
HP = ["naive", "maxt", "akmhybrid", "holdout"]
L = ["\\begin{tabular}{@{}llr" + "rr" * len(HP) + "@{}}", "\\toprule",
     " & & & " + " & ".join("\\multicolumn{2}{c}{%s}" % PN[P] for P in HP) + "\\\\",
     "".join("\\cmidrule(lr){%d-%d}" % (4 + 2 * i, 5 + 2 * i) for i in range(len(HP))),
     "pool & $K$ & & " + " & ".join("95\\% & 90\\%" for _ in HP) + "\\\\", "\\midrule"]
for pool in "AB":
    for K in (8, 32):
        L.append(f"{pool} & {K} & & " + " & ".join(f"{N(f'Head{pool}K{K}{P}a5')} & {N(f'Head{pool}K{K}{P}a10')}" for P in HP) + "\\\\")
L += ["\\bottomrule", "\\end{tabular}"]
write("app_cov_head", L)
print("wrote", sorted(os.listdir(OUT)))
