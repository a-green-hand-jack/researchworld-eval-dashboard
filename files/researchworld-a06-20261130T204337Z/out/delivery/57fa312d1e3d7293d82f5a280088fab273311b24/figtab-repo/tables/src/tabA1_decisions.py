"""Table A1: false-claim rates of the claim rules by pair type, naive vs corrected reports (C3, false-claim side; confirmation part).

usage: tabA1_decisions.py DECISIONS.csv OUT.tex
Reads: results/decisions.csv (`split == confirm`, N = 100 items; one row per pair type x K ratio x report x claim rule).
A claim "better by more than delta" is false when the true difference is <= 0 (primary, pre-registered `false_claim`); the
strict reading (false when the true difference is < delta) is `false_claim_strict` and is shown for delta = 2 pt.
Pair types and the K ratio drawn (K_A / K_B as in the file): tuned vs untuned reference (19), tuned vs the pool's best (positive
control; 19), same tuner with a 4x search budget (4), two disjoint halves of the pool (exact null), random search vs successive
halving. Rates are percentages with the Monte-Carlo 95% half-width in the caption's convention (not printed): the largest half-width
over the table is printed in the last row. Power and mis-ranking are not tabulated (the confirmation configurations are near-tied).
"""
import sys
import pandas as pd

src, out = sys.argv[1:3]
d = pd.read_csv(src)
d = d[(d.split == "confirm") & (d.N == 100)]
PAIRS = [("tuned_vs_ref", 19.0, "Tuned vs untuned reference"), ("tuned_vs_best", 19.0, "Positive control: tuned vs pool's best"),
         ("K_budget", 4.0, "Same tuner, $K_A/K_B=4$"), ("null_halves", 1.0, "Exact null: disjoint pool halves"),
         ("search_alg", 1.0, "Random search vs halving")]
LAB2 = {"tuned_vs_ref": "Tuned vs untuned ref.", "tuned_vs_best": "Positive control", "K_budget": "Same tuner, budget ratios",
        "null_halves": "Exact null", "search_alg": "Random search vs halving"}
REPORT = [("naive", "naive"), ("R3", "R3 bootstrap"), ("CF", "R4 log correction"), ("split", "R1 split")]
COLS = [("est", 0.0, False, "$>0$"), ("est", 0.01, False, "$>1$"), ("est", 0.02, False, "$>2$"),
        ("lb", 0.0, False, "$>0$"), ("lb", 0.01, False, "$>1$"), ("lb", 0.02, False, "$>2$"),
        ("est", 0.02, True, "est."), ("lb", 0.02, True, "bound")]
lines = ["\\footnotesize", "\\setlength{\\tabcolsep}{3.2pt}",
         "\\begin{tabular}{@{}lrrrrrrrr@{}}", "\\toprule",
         " & \\multicolumn{3}{c}{Estimate rule} & \\multicolumn{3}{c}{Bound rule} & "
         "\\multicolumn{2}{c}{Strict $>2$} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\\cmidrule(lr){8-9}",
         "Report; claim margin (pt) & " + " & ".join(c[3] for c in COLS) + " \\\\", "\\midrule"]
hw = 0.0
for pi, (pt, kr, plab) in enumerate(PAIRS):
    x = d[(d.ptype == pt) & (d.Kratio == kr)]
    meta = x.iloc[0]
    for ri, (rep, rlab) in enumerate(REPORT):
        cells = []
        for kind, delta, strict, _ in COLS:
            z = x[(x.report == rep) & (x.rule_kind == kind) & (abs(x.delta - delta) < 1e-9)]
            assert len(z) == 1, (pt, rep, kind, delta)
            z = z.iloc[0]
            v, lo, hi = (z.false_claim_strict, z.strict_lo, z.strict_hi) if strict else (z.false_claim, z.lo, z.hi)
            hw = max(hw, (hi - lo) / 2)
            cells.append(f"{v*100:.1f}")
        if ri == 0:
            lines.append(f"\\multicolumn{{9}}{{@{{}}l}}{{\\textit{{{plab}}} ({int(meta.n_distinct_pools)} pools of configurations, {int(meta.n_disjoint_pools)} disjoint)}} \\\\")
        lines.append(f"~~{rlab} & " + " & ".join(cells) + " \\\\")
    if pi < len(PAIRS) - 1:
        lines.append("\\midrule")
# equivalence of the corrected and the naive lower-bound rule at margin 2 pt, over all K ratios and N (the pre-stated reading)
e = pd.read_csv(src)
e = e[(e.split == "confirm") & (e.claim_rule == "lb>2pt")]
lines += ["\\midrule",
          "\\multicolumn{9}{@{}l}{\\textit{Bound $>2$ equivalent to naive: rows / total rows (setting $\\times$ $N$)}} \\\\"]
for pt, kr, plab in PAIRS:
    x = e[e.ptype == pt]
    cs = []
    for rep, rlab in REPORT[1:]:
        y = x[x.report == rep]
        cs.append(f"\\multicolumn{{2}}{{c}}{{{rlab.split()[0]} {int(y.fc_equivalent_5pt.sum())}/{len(y)}}}")
    nv = x[x.report == "naive"].claim_rate.max() * 100
    lines.append(f"~~{LAB2[pt]} & " + " & ".join(cs) + f" & \\multicolumn{{2}}{{c}}{{naive $\\leq${nv:.1f}\\%}} \\\\")
lines += ["\\bottomrule", "\\end{tabular}", ""]
print(f"largest Monte-Carlo 95% half-width: {hw*100:.2f} pt")
open(out, "w").write("\n".join(lines))
