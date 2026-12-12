"""T4: empirical coverage of nominal 95% intervals. Block 1 (E1, Bernoulli 0.5): median over 5 graph families; HC / cluster-robust (CR) /
Chin Monte-Carlo variance (only computed for reg_int). Blocks 2-3 (E4): Bernoulli vs cluster design (Louvain res. 1), median over the 7 graph settings."""
from common import *

def med(s, est, col):
    v = s[s.est == est][col].dropna()
    return f2(v.median()) if len(v) else "--"

L = [r"\begin{tabular}{llrrrrrrr}", r"\toprule",
     r" & & \multicolumn{2}{c}{Regression} & \multicolumn{2}{c}{Oracle-form} & \multicolumn{3}{c}{Reg.+interaction} \\",
     r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-9}",
     r"Design & Outcome & HC & CR & HC & CR & HC & CR & Chin \\", r"\midrule"]
e1 = pick(cells("E1"), o_delta=0.0, o_gamma=1.0, design="bern_0.5", **BASE_O)
for k, sh in enumerate(["frac", "sat", "twohop", "thresh"]):
    s = e1[e1.o_shape == sh]
    L.append(("Bernoulli (E1)" if k == 0 else "") + f" & {SHAPE_LABEL[sh]} & " + " & ".join(
        [med(s, "reg_frac", "cover_hc"), med(s, "reg_frac", "cover_cl"), med(s, "oracle", "cover_hc"), med(s, "oracle", "cover_cl"),
         med(s, "reg_int", "cover_hc"), med(s, "reg_int", "cover_cl"), med(s, "reg_int", "cover_chin")]) + r" \\")
e4 = pick(cells("E4"), o_delta=0.0, o_gamma=1.0, **BASE_O)
for dsg, lab in [("bern_0.5", "Bernoulli (E4)"), ("clus_0.5_1.0", "Cluster (E4)")]:
    L.append(r"\midrule")
    for k, sh in enumerate(["sat", "pow3", "twohop"]):
        s = e4[(e4.o_shape == sh) & (e4.design == dsg)]
        L.append((lab if k == 0 else "") + f" & {SHAPE_LABEL[sh]} & " + " & ".join(
            [med(s, "reg_frac", "cover_hc"), med(s, "reg_frac", "cover_cl"), med(s, "oracle", "cover_hc"), med(s, "oracle", "cover_cl"), "--", "--", "--"]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}"]
write_table("T4_coverage", L)
