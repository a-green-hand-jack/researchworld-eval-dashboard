r"""Appendix Table A4 (C10, P6): coverage of the extrapolation-sensitivity interval on the confirmatory block, and its equal-width controls.
Rows: mechanisms (a)-(h) pooled over the confirmatory graph families (SBM, Holme-Kim, log-normal), d in {5, 20, 80}, p in {.25, .5, .75}, s in {.25, .5, .75}, Bernoulli
design, noise level 0.5 (`p6/p6_confirmatory_curve_by_mechanism.csv`, primary population, kappa at the FROZEN values of `p6/p6_frozen.json`: B1 kappa = 1; B2 kappa = 0.25,
the floor of the grid, so read "<= 0.25").
Columns: mean coverage and mean width (2 x half-width / tau) of the P6 interval for B1 and B2; the HC0 interval at the same 90% level; coverage of the two equal-width
controls of B1: C1 (HC0 inflated per cell to that cell's median P6 width) and C2 (HC0 inflated by one global factor to the mean P6 width).
Bottom rows: the pre-registered pass rule (group mean over 9 groups, lowest group; `p6_confirmatory_passrule.csv`).
Usage: t4_p6_coverage.py RESULTS_DIR OUT_DIR
"""
import argparse
import pathlib

import pandas as pd

import common

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("out")
a = ap.parse_args()
P = pathlib.Path(a.data) / "p6"
_, meta = common.load(a.data, "cells")
o = common.out_dir(meta, a.out)
fz = __import__("json").load(open(P / "p6_frozen.json"))
K = {"B1": float(fz.get("B1", {}).get("kappa_hat", 1.0)), "B2": float(fz["B2"]["kappa_hat"])}
assert K == {"B1": 1.0, "B2": 0.25}, K   # the column headers below name the frozen values
c = pd.read_csv(P / "p6_confirmatory_curve_by_mechanism.csv")
pr = pd.read_csv(P / "p6_confirmatory_passrule.csv").set_index("bound")
MN = dict(zip("abcdefgh", ["(a) linear", "(b) count", "(c) saturating", "(d) threshold", "(e) multi-hop", "(f) interaction",
                           "(g) convex$^*$", "(h) sigmoid$^*$"]))
b1 = c[(c.bound == "B1") & (c.kappa == K["B1"])].set_index("mechanism")
b2 = c[(c.bound == "B2") & (c.kappa == K["B2"])].set_index("mechanism")
assert len(b1) == 8 and len(b2) == 8 and (b1.cells == b2.cells).all()
f = lambda x: f"{x:.2f}"
tex = [r"{\setlength{\tabcolsep}{3.5pt}\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
       r"& \multicolumn{2}{c}{P6, B1 ($\kappa=1$)} & \multicolumn{2}{c}{P6, B2 ($\kappa\le0.25$)} & \multicolumn{2}{c}{HC0, 90\%} & \multicolumn{2}{c}{B1, equal-width HC0} \\",
       r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}",
       r"& cov. & width & cov. & width & cov. & width & C1 & C2 \\", r"\midrule"]
out = []
for m in "abcdefgh":
    r1, r2 = b1.loc[m], b2.loc[m]
    tex.append(f"{MN[m]} & {f(r1['cov'])} & {r1.width:.1f} & {f(r2['cov'])} & {r2.width:.1f} & {f(r1.hc90_cov)} & {r1.hc90_width:.2f} & {f(r1.cov_c1)} & {f(r1.cov_c2)} \\\\")
    out.append(dict(mechanism=m, cells=int(r1.cells), B1_kappa=K["B1"], B1_cov=r1["cov"], B1_width=r1.width, B2_kappa=K["B2"], B2_cov=r2["cov"], B2_width=r2.width,
                    hc90_cov=r1.hc90_cov, hc90_width=r1.hc90_width, B1_cov_c1=r1.cov_c1, B1_width_c1=r1.width_c1, B1_cov_c2=r1.cov_c2, B1_width_c2=r1.width_c2))
tex += [r"\midrule",
        f"group mean (9 groups) & {f(pr.loc['B1'].group_mean_coverage)} & & {f(pr.loc['B2'].group_mean_coverage)} & & {f(pr.loc['B1'].hc90_group_mean)} & & & \\\\",
        f"lowest group & {f(pr.loc['B1'].min_group_coverage)} & & {f(pr.loc['B2'].min_group_coverage)} & & & & & \\\\"]
out.append(dict(mechanism="group mean (9 groups)", B1_cov=pr.loc["B1"].group_mean_coverage, B2_cov=pr.loc["B2"].group_mean_coverage, hc90_cov=pr.loc["B1"].hc90_group_mean))
out.append(dict(mechanism="lowest group", B1_cov=pr.loc["B1"].min_group_coverage, B2_cov=pr.loc["B2"].min_group_coverage))
tex += [r"\bottomrule", r"\end{tabular}}"]
(o / "t4_p6_coverage.tex").write_text("\n".join(tex) + "\n")
pd.DataFrame(out).to_csv(o / "t4_p6_coverage.csv", index=False)
print("rows:", len(out))
