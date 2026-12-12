"""Appendix Table A3 (K0/K0b): estimator-family means and contrasts by hold-out regime, n = 100, and
Appendix Table A4 (K6): paired difference in pairwise accuracy to the random sample mean with the minimal detectable difference.
Reads family_contrasts.csv and pairwise_mdd.csv; writes LaTeX tabular fragments (booktabs)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import common

data_dir, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
N = 100

# ---- Table A3
fc = common.read(data_dir, "family_contrasts.csv")
fc = fc[fc.benchmark.str.startswith("pooled") & (fc.n == N)]
Q = ["r_corrected_mean", "r_prediction_only_mean", "delta_family (pred-only minus corrected)",
     "delta_matched_IRT (irt_rand minus irt_aipw)"]
LEVEL = [("R0 random", "Random (R0)"), ("Control: mid-block (r2_4,r2_5)", "Mid-rank"),
         ("R1 top-10%", "Strongest (R1)"), ("R2 block 0", "Weakest"),
         ("Control: random hold-out, half sources", "R0, half the sources"),
         ("Control: top-10%, weakest-50% sources", "Strongest, weak sources"),
         ("R3 organisation hold-out", "Organisation (R3)")]
# (regime, regime_b, label): the quantity in regime minus the same quantity in regime_b
CHANGE = [("R1 top-10%", "R0 random", "Strongest $-$ random"),
          ("R1 top-10%", "Control: mid-block (r2_4,r2_5)", "Strongest $-$ mid-rank"),
          ("Control: bottom-10% (r2_0)", "R0 random", "Weakest $-$ random"),
          ("Control: mid-block (r2_4,r2_5)", "R0 random", "Mid-rank $-$ random"),
          ("Control: random hold-out, half sources", "R0 random", "Half sources $-$ random"),
          ("Control: top-10%, weakest-50% sources", "R1 top-10%", "Weak sources $-$ strongest"),
          ("R3 organisation hold-out", "R0 random", "Organisation $-$ random")]


def cell(v):
    f = "{:.2f}"
    return (f.format(v.value) + " [" + f.format(v.ci_lo) + ", " + f.format(v.ci_hi) + "]").replace("-", "$-$")


def get(reg, regb, q):
    d = fc[(fc.regime == reg) & (fc.quantity == (q if regb is None else q + " [regime minus regime_b]"))]
    d = d[d.regime_b.isna()] if regb is None else d[d.regime_b == regb]
    assert len(d) == 1, (reg, regb, q)
    return d.iloc[0]


s = (r"{\scriptsize\setlength{\tabcolsep}{1.5pt}" "\n" r"\begin{tabular}{@{}lcccc@{}}" "\n" r"\toprule" "\n"
     r" & Corrected & Prediction-only & Pred.-only $-$ & Matched IRT: \\" "\n"
     r" & ratio & ratio & corrected & random $-$ corrected \\" "\n" r"\midrule" "\n"
     r"\multicolumn{5}{@{}l}{\textit{Ratio to the random sample mean, family mean}} \\" "\n")
for reg, lab in LEVEL:
    s += lab + " & " + " & ".join(cell(get(reg, None, q)) for q in Q) + r" \\" "\n"
s += r"\midrule" "\n" r"\multicolumn{5}{@{}l}{\textit{Change between regimes (first minus second)}} \\" "\n"
for reg, regb, lab in CHANGE:
    s += lab + " & " + " & ".join(cell(get(reg, regb, q)) for q in Q) + r" \\" "\n"
s += r"\bottomrule" "\n" r"\end{tabular}}" "\n"
p = os.path.join(out_dir, "tableA3_family_contrasts.tex")
open(p, "w").write(s)
common.write_provenance(p, data_dir, ["family_contrasts.csv"],
    subset=f"n = {N}; 7 Open LLM matrices pooled with equal weight per benchmark; non-degenerate test models; pooled rows of family_contrasts.csv; "
           "'Weakest 10%' = R2 block 0 for the levels and Control bottom-10% (r2_0) for the changes (identical rows); mid-rank = blocks 4 and 5 for the contrasts",
    script="src/tables_contrasts.py",
    note="Set in \\scriptsize (7 pt at the 10 pt base) to fit the text width. Families are fixed by what the estimator does (corrected: difference, regression x3, post-/pre-stratified, IRT + residual correction; prediction-only: anchor points, "
         "IRT random items, anchors + IRT); each cell is the mean over the family's members of MAE / random-mean MAE. CI: nested bootstrap (organisations x draws), 95% percentile. "
         "A change is a difference between two sets of test models (not the same models; the same-model contrast is mechanism_same_model_contrast.csv). Exploratory: the two-family contrast was formed after data-v0.1 was seen.")

# ---- Table A4
pm = common.read(data_dir, "pairwise_mdd.csv")
pm = pm[pm.n == N]
M2 = [("reg_sf", "Regression (solve rate + frontier)"), ("irt_aipw", "IRT + residual correction")]
BINS = list(pm.gap_bin.unique())
LAB = {"[0.0, 0.5)": "$<0.5$", "[0.5, 1.0)": "0.5--1", "[1.0, 2.0)": "1--2", "[2.0, 4.0)": "2--4", "[4.0, 100.0)": "$\\geq 4$"}
s = (r"{\footnotesize\setlength{\tabcolsep}{3pt}" "\n" r"\begin{tabular}{@{}lrc" + "cc" * len(M2) + r"@{}}" "\n" r"\toprule" "\n"
     r"True gap & Pairs & Random mean & " + " & ".join(r"\multicolumn{2}{c}{" + t + "}" for _, t in M2) + r" \\" "\n"
     r"(points) & & accuracy & " + " & ".join(r"Diff.\ [95\% CI], pp & MDD, pp" for _ in M2) + r" \\" "\n" r"\midrule" "\n")
for g in BINS:
    r0 = pm[(pm.gap_bin == g) & (pm.method == M2[0][0])].iloc[0]
    row = [LAB[g], f"{int(r0.pairs)}", f"{r0.acc_random_mean:.3f}"]
    for m, _ in M2:
        r = pm[(pm.gap_bin == g) & (pm.method == m)].iloc[0]
        assert r.pairs == r0.pairs and abs(r.acc_random_mean - r0.acc_random_mean) < 1e-9
        row += [(f"{100*r['diff']:.2f} [{100*r.diff_lo:.2f}, {100*r.diff_hi:.2f}]").replace("-", "$-$"), f"{100*r.mdd_80pct_power:.2f}"]
    s += " & ".join(row) + r" \\" "\n"
s += r"\bottomrule" "\n" r"\end{tabular}}" "\n"
p = os.path.join(out_dir, "tableA4_pairwise_mdd.tex")
open(p, "w").write(s)
common.write_provenance(p, data_dir, ["pairwise_mdd.csv"],
    subset=f"n = {N}; strongest-10% hold-out (R1), pairs of test models within the strongest-10% group of each benchmark, 7 Open LLM matrices pooled; "
           "accuracy = share of pairs whose estimates are ordered as the true scores, by bin of the true-score gap",
    script="src/tables_contrasts.py",
    note="Difference = pairwise accuracy of the method minus that of the random sample mean on the same pairs and the same item draws; "
         "CI: organisation bootstrap only; MDD = 2.8 SE, the difference detectable with 80% power (two-sided 5%); the SE is small because both estimators share the items of each draw.")
