"""Table 3b (C6): coverage of the true GATE by 95% intervals on the two public graphs,
full graph / edges thinned to keep 25% / node subsample n=1000, Bernoulli(0.5), sigma=1, R=300 (MC SE of a coverage <= .029).
Columns per estimator: coverage of the TRUE GATE with the iid-OLS, HC0 and assignment-bootstrap SE; coverage of the estimator's own
simulated mean with the HC0 SE (isolates the SE from the bias).
usage: tab3_cov.py OUT.tex"""
import os, sys
import numpy as np
import data

out = sys.argv[1] if len(sys.argv) > 1 else "out/tab3_public_coverage.tex"
c = data.read("summary_c6_ci")
c = c[(c.p == 0.5) & (c.sigma == 1.0) & (c.design == "bernoulli")]
assert (c.R == 300).all() and c.est.isin(["frac", "frac_quad"]).all()
GR = [("stanford3", "Stanford3"), ("egofb", "ego-Facebook")]
SET = [("full", "full"), ("thin", "25\\% edges"), ("sub", "$n=1000$")]
MECH = [("linear", "linear"), ("sat", "saturating"), ("thresh75", "threshold")]
EST = ["frac", "frac_quad"]
COLS = ["cover_naive", "cover_hc", "cover_boot", "cover_hc_ctr"]
f = lambda v: f"{v:.2f}"[1:] if v < 1 else "1.00"
L = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{2pt}", "\\begin{tabular}{@{}lllrrrrrrrr@{}}\\toprule",
     " & & & \\multicolumn{4}{c}{fraction OLS} & \\multicolumn{4}{c}{fraction + quadratic OLS} \\\\",
     "\\cmidrule(lr){4-7}\\cmidrule(l){8-11}",
     "graph & mechanism & baseline" + " & naive & HC & boot. & HC own" * 2 + " \\\\ \\midrule"]
n = 0
for gi, (gk, gl) in enumerate(GR):
    L.append(f"\\multicolumn{{11}}{{@{{}}l}}{{\\emph{{{gl}}}}} \\\\")
    for si, (sk, sl) in enumerate(SET):
        for mi, (mk, ml) in enumerate(MECH):
            for bd, bl in ((0.0, "flat"), (0.5, "degree-dep.")):
                cells = []
                for e in EST:
                    r = c[(c.graph == gk) & (c.setting == sk) & (c.mech == mk) & (c.beta_deg == bd) & (c.est == e)]
                    assert len(r) == 1, f"tab3_cov: {gk}/{sk}/{mk}/{bd}/{e}: {len(r)} rows"
                    cells += [f(r.iloc[0][k]) for k in COLS]
                    n += 1
                d = c[(c.graph == gk) & (c.setting == sk)].dbar.iloc[0]
                lead = f"{sl}, $\\bar d$={d:.0f}" if (mi == 0 and bd == 0.0) else ""
                L.append(f"{lead} & {ml if bd == 0.0 else ''} & {bl} & " + " & ".join(cells) + " \\\\")
        if si < len(SET) - 1: L.append("\\addlinespace[2pt]")
    if gi < len(GR) - 1: L.append("\\midrule")
L.append("\\bottomrule\\end{tabular}\\endgroup")
assert n == len(c) == 72
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
open(out, "w").write("\n".join(L) + "\n")
print("tab3_cov:", data.provenance(), "| rows", n, "| min/max coverage", c[COLS].min().min().round(2), c[COLS].max().max().round(2))
