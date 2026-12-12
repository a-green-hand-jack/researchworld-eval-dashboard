"""Table 3 (C6): the public graphs along a degree sweep. Bias and SD (MC SE in parentheses, in units of the last digit) of the
fraction and count OLS GATE estimates, flat and degree-dependent unit baselines, saturating mechanism, Bernoulli(0.5), R=300.
usage: tab3.py OUT.tex [keep|nsub] [mech]   keep = edge thinning at the share of edges kept, nsub = node subsampling to n nodes."""
import math, os, sys
import numpy as np
import data

out = sys.argv[1] if len(sys.argv) > 1 else "out/tab3_public.tex"
KIND = sys.argv[2] if len(sys.argv) > 2 else "keep"
MECH = sys.argv[3] if len(sys.argv) > 3 else "sat"
c = data.read("summary_c6_public")
c = c[(c.mech == MECH) & (c.sweep_kind == KIND) & (c.p == 0.5) & (c.sigma == 1.0) & (c.design == "bernoulli") & c.est.isin(["frac", "count"])]
GR = [("stanford3", "Stanford3"), ("egofb", "ego-Facebook")]
BD = [0.0, 0.5]
EST = ["frac", "count"]


def num(v, se):
    s = f"{abs(v):.3f}"
    s = s[1:] if s.startswith("0.") else s
    sign = "$-$" if v < 0 and round(abs(v), 3) > 0 else ""
    return f"{sign}{s}({max(1, math.ceil(se * 1000 - 1e-9))})"


L = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}llr" + "r" * 8 + "@{}}\\toprule",
     " & & & \\multicolumn{4}{c}{flat baseline} & \\multicolumn{4}{c}{degree-dependent baseline} \\\\",
     "\\cmidrule(lr){4-7}\\cmidrule(l){8-11}",
     " & & & \\multicolumn{2}{c}{fraction OLS} & \\multicolumn{2}{c}{count OLS} & \\multicolumn{2}{c}{fraction OLS} & \\multicolumn{2}{c}{count OLS} \\\\",
     "\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9}\\cmidrule(l){10-11}",
     ("graph & kept & $\\bar d$ " if KIND == "keep" else "graph & $n$ & $\\bar d$ ") + "& bias & SD " * 4 + "\\\\ \\midrule"]
nrow = 0
for gi, (g, gl) in enumerate(GR):
    t = c[c.graph == g]
    for si, sv in enumerate(sorted(t.sweep_value.unique())):
        cells = []
        for bd in BD:
            for e in EST:
                r = t[(t.sweep_value == sv) & (t.beta_deg == bd) & (t.est == e)]
                assert len(r) == 1, f"tab3: {g} {sv} {bd} {e}: {len(r)} rows"
                r = r.iloc[0]
                assert r.n_nan == 0 and r.R == 300
                cells.append(num(r.bias, r.se_bias) + " & " + num(r.sd, r.se_sd))
        dbar = r.dbar
        first = f"{int(round(100 * sv))}\\%" if KIND == "keep" else f"{int(r.n)}"
        L.append((gl if si == 0 else "") + f" & {first} & {dbar:.1f} & " + " & ".join(cells) + " \\\\")
        nrow += 1
    if gi == 0: L.append("\\addlinespace")
L.append("\\bottomrule\\end{tabular}\\endgroup")
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
open(out, "w").write("\n".join(L) + "\n")
print("tab3:", data.provenance(), "| kind", KIND, "mech", MECH, "| rows", nrow, "| R", sorted(c.R.unique()))
