r"""Appendix Table A7 (C13): the corner-cell crossover rule against the measured winner (Hajek q = 1 versus the Chin regression), post-results prediction.
Rows: (set, noise multiple), the noise multiple 0.5 first (`snipe/sn_crossover.csv`); sets `original` (exploratory after results) and `confirmatory` (the block that tests it).
Columns: estimable cells of all cells (Hajek q = 1 is estimable where defined in >= 95% of the draws; the rest are counted in `sn_crossover_nonestimable.csv`), agreement of the
rule with the measured winner, of the two references (majority class; 'Hajek wins iff N1 >= 20 and N0 >= 20'), the differences with the group-bootstrap 95% interval
(groups = mechanism x graph family) and the Kish variant of the variance (defined after the result, exploratory); panel B: measured and predicted Hajek wins, wrong
predictions, median measured/predicted variance. The pass bar is in the CSV only (it needs agreement above 1 once the regression wins in >= 95% of cells; Outline rev. 22).
Usage: t7_crossover.py RESULTS_DIR OUT_DIR
"""
import argparse
import pathlib

import pandas as pd

import common

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("out")
a = ap.parse_args()
S = pathlib.Path(a.data) / "snipe"
_, meta = common.load(a.data, "cells")
o = common.out_dir(meta, a.out)
c = pd.read_csv(S / "sn_crossover.csv")
c["o"] = c.sigma.map({0.5: 0, 0.25: 1, 1.0: 2}); c["so"] = c.set.map({"original": 0, "confirmatory": 1})
c = c.sort_values(["o", "so"]).reset_index(drop=True)
neg = lambda s: s.replace("-", "$-$")
iv = lambda d, lo, hi: neg(f"{d:.2f} [{lo:.2f}, {hi:.2f}]")
blk = lambda r: r.set[:4] + "."
tex = [r"\noindent\textbf{A}\enspace agreement of the rule with the measured winner, over the cells where H\'ajek $q=1$ is estimable\par\smallskip",
       r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llrrrrrrr@{}}", r"\toprule",
       r"& & & \multicolumn{4}{c}{agreement} & \multicolumn{2}{c}{rule minus} \\", r"\cmidrule(lr){4-7}\cmidrule(lr){8-9}",
       r"block & $\sigma$ & est. & rule & maj. & $N\ge20$ & Kish$^\dagger$ & majority & $N\ge20$ \\", r"\midrule"]
out = []
for _, r in c.iterrows():
    if r.o == 1 and r.so == 0:
        tex.append(r"\midrule")
    tex.append(f"{blk(r)} & {r.sigma:g} & {int(r.n_estimable)}/{int(r.n_cells_total)} & {r.agreement:.2f} & {r.agreement_majority_class:.2f} & {r.agreement_rule_N_ge_20:.2f} & {r.agreement_variant_kish:.2f} & "
               f"{iv(r.diff_vs_majority, r.diff_vs_majority_ci_lo, r.diff_vs_majority_ci_hi)} & {iv(r.diff_vs_rule20, r.diff_vs_rule20_ci_lo, r.diff_vs_rule20_ci_hi)} \\\\")
    ne = int(r.n_estimable)
    out.append(dict(set=r.set, sigma=r.sigma, n_cells_total=int(r.n_cells_total), n_estimable=ne, n_not_estimable=int(r.n_not_estimable), n_groups=int(r.n_groups),
                    agreement_rule=r.agreement, agreement_majority_class=r.agreement_majority_class, agreement_rule_N_ge_20=r.agreement_rule_N_ge_20,
                    diff_vs_majority=r.diff_vs_majority, diff_vs_majority_ci_lo=r.diff_vs_majority_ci_lo, diff_vs_majority_ci_hi=r.diff_vs_majority_ci_hi,
                    diff_vs_rule20=r.diff_vs_rule20, diff_vs_rule20_ci_lo=r.diff_vs_rule20_ci_lo, diff_vs_rule20_ci_hi=r.diff_vs_rule20_ci_hi, pass_bar=bool(r.pass_bar),
                    share_hajek_wins_measured=r.share_hajek_wins_measured, share_hajek_wins_predicted=r.share_hajek_wins_predicted,
                    n_hajek_wins_measured=round(r.share_hajek_wins_measured * ne), n_predicted_wins=int(r.pred_hajek_true_pos + r.pred_hajek_false_pos),
                    pred_true_pos=int(r.pred_hajek_true_pos), pred_false_pos=int(r.pred_hajek_false_pos), pred_false_neg=int(r.pred_chin_false_neg),
                    median_var_ratio_meas_over_pred=r.median_var_ratio_meas_over_pred, p10_var_ratio=r.p10_var_ratio, p90_var_ratio=r.p90_var_ratio,
                    median_var_ratio_meas_over_pred_kish=r.median_var_ratio_meas_over_pred_kish,
                    agreement_kish_exploratory=r.agreement_variant_kish, agreement_variant_chin_sd=r.agreement_variant_chin_sd))
tex += [r"\bottomrule", r"\end{tabular}}\par\bigskip",
        r"\noindent\textbf{B}\enspace why: cells won by H\'ajek, wins predicted by the rule, measured over predicted variance (median [10th, 90th])\par\smallskip",
        r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
        r"block & $\sigma$ & measured wins & predicted wins & of which wrong & variance ratio & Kish$^\dagger$ \\", r"\midrule"]
for _, r in c.iterrows():
    if r.o == 1 and r.so == 0:
        tex.append(r"\midrule")
    ne = int(r.n_estimable)
    tex.append(f"{blk(r)} & {r.sigma:g} & {round(r.share_hajek_wins_measured * ne)} & {int(r.pred_hajek_true_pos + r.pred_hajek_false_pos)} & {int(r.pred_hajek_false_pos)} & "
               f"{r.median_var_ratio_meas_over_pred:.1f} [{r.p10_var_ratio:.1f}, {r.p90_var_ratio:.1f}] & {r.median_var_ratio_meas_over_pred_kish:.2f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}}"]
(o / "t7_crossover.tex").write_text("\n".join(tex) + "\n")
pd.DataFrame(out).to_csv(o / "t7_crossover.csv", index=False)
print("rows:", len(out))
