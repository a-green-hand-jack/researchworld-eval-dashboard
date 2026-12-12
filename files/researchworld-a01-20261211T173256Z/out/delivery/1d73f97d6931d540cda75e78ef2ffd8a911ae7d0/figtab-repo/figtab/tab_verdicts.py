"""Table 3 (claims C2, C3, C4, C7): the pre-registered tests R1-R5 with their numbers and CIs, one column per board.
All cells come from results/analysis/*.csv (nothing typed by hand); verdict letters: S supported, P partial, F failed (R1: the file's verdict_R1),
R2: 'none' = no rule is lowest for 90% of targets (not refuted dominance), R4/R5 as defined in the caption. R3: held-out R^2 of the gap alone (HELM coefficients applied unchanged; HELM column = grouped CV R^2 on HELM), F when below 0.90 (all rules but the exact mean).
Usage: tab_verdicts.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json, re
import numpy as np, pandas as pd
from data import *
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
A = lambda f: rd(res, os.path.join("analysis", f))
BOARDS = [("helm", "HELM"), ("olb6", "OLLB-6"), ("olb_fine", "OLLB-37")]
pc = lambda x: "%d" % round(100 * x)
V = {"supported": "S", "partial support": "P", "failed": "F"}
rows = []
def r1(rule, B):
    cells = []
    for b, _ in BOARDS:
        d = A(f"e1_{b}_R1.csv"); d = d[(d.rule == rule) & np.isclose(d.B, B) & (d.variant == "inf")]
        if d.empty: cells.append("--"); continue
        x = d.iloc[0]; v = V.get(x.verdict_R1.split(" ")[0] if x.verdict_R1.startswith("supported") else x.verdict_R1, "F" if x.verdict_R1.startswith("failed") else "inf")
        cells.append(f"{pc(x.p_more_breadth)} [{pc(x.p_lo)}, {pc(x.p_hi)}] {v}")
    return cells
for B in (20, 100):
    for rule in ("median", "plurality", "copeland"):
        rows.append((f"R1, {rule}, $B{{=}}{B}$" if rule == "median" else f"\\phantom{{R1, }}{rule}", r1(rule, B)))
# R2: the rule with the largest share of lowest depth
def r2(B):
    cells = []
    for b, _ in BOARDS:
        d = A(f"e1_{b}_R2.csv"); d = d[np.isclose(d.B, B)].sort_values("share_lowest", ascending=False).iloc[0]
        cells.append(f"{d.rule} {pc(d.share_lowest)}" + (r" \,(dominates)" if d.share_lowest >= 0.9 else r" \,(none)"))
    return cells
rows.append((r"R2, top rule share (\%), $B{=}100$", r2(100)))
# R4: HELM slope of the breadth ratio per +10 subjects; OLLB-37 change of the log breadth ratio m=6 -> 37 against the flat mean and against the official hierarchical mean
r4 = A("e2_helm_R4.csv"); r4 = r4[(r4.x == "m") & np.isclose(r4.Bsig, 1.0)]; o4 = A("e2_olb_R4.csv"); o4 = o4[np.isclose(o4.Bsig, 1.0)]
ci = lambda y: "--" if y.empty else f"{y.iloc[0].logratio_change_m6_to_m37:+.2f} [{y.iloc[0].lo:+.2f}, {y.iloc[0].hi:+.2f}]"
rows.append((r"\emph{R4, $B{=}1\sigma$, flat mean (HELM: slope per 10 subjects; OLLB-37: change of the log ratio, 6 to 37 tasks)}", None))
for rule in ("median", "plurality", "min"):
    x = r4[r4.rule == rule].iloc[0]; h = f"{10*x.slope:+.2f} [{10*x.lo:+.2f}, {10*x.hi:+.2f}]"
    rows.append((r"\quad " + rule, [h, "--", ci(o4[(o4.rule == rule) & (o4.mean_variant == "flat")])]))
rows.append((r"\emph{R4, OLLB-37, official hierarchical mean (change of the log ratio)}", None))
for rule in ("median", "plurality"): rows.append((r"\quad " + rule, ["--", "--", ci(o4[(o4.rule == rule) & (o4.mean_variant == "hier")])]))
# R3: R^2 of log price from the gap alone, HELM fit applied to the other boards (pre-registered threshold 0.90)
e4 = A("e4.csv"); e4 = e4[e4.spec == "gap"].set_index("rule")
fm = lambda v: f"{v:.0f}" if abs(v) >= 100 else f"{v:.2f}"
def r3c(rule, bd):
    x = e4.loc[rule]; v = x[f"r2_heldout_{bd}"]
    return "--" if pd.isna(v) else f"{fm(v)} [{fm(x[f'r2_heldout_{bd}_lo'])}, {fm(x[f'r2_heldout_{bd}_hi'])}] " + ("S" if x[f"r2_heldout_{bd}_lo"] >= 0.9 else "F")
rows.append((r"\emph{R3, $R^2$ of the gap alone, HELM fit applied unchanged (HELM: cross-validated by family)}", None))
for rule in ("borda", "median", "min", "copeland", "plurality"):
    rows.append((r"\quad " + rule, [f"{e4.loc[rule].r2_cv_fam:.2f}", r3c(rule, "olb6"), r3c(rule, "olb_fine")]))
# R5: unit robustness, Kendall tau of the rule ordering by B* between units
t = A("units_tau.csv")
def r5(pair):
    cells = []
    for b, _ in BOARDS:
        y = t[(t.board == b) & (((t.unit_a == pair[0]) & (t.unit_b == pair[1])) | ((t.unit_a == pair[1]) & (t.unit_b == pair[0])))]
        cells.append("--" if y.empty else f"{y.iloc[0].kendall_tau:+.2f}")
    return cells
for pair, nm in [(("points", "sigma"), "points vs $\\sigma$"), (("points", "headroom"), "points vs headroom")]: rows.append((f"R5, $\\tau$, {nm}", r5(pair)))
tex = lambda c: re.sub(r"(?<![\w$])([+-])(?=\d)", lambda m: "$" + m.group(1).replace("-", "-") + "$", c)
L = [r"\begin{tabular}{@{}l l l l@{}}", r"\toprule", "Test & " + " & ".join(n for _, n in BOARDS) + r" \\", r"\midrule"]
L += [f"{a} & " + " & ".join(tex(x) for x in c) + r" \\" if c is not None else r"\multicolumn{4}{@{}l}{" + a + r"} \\" for a, c in rows]
L += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_verdicts.tex"), "w").write("\n".join(L) + "\n")
json.dump(provenance(res), open(os.path.join(out, "tab_verdicts.json"), "w"), indent=1)
