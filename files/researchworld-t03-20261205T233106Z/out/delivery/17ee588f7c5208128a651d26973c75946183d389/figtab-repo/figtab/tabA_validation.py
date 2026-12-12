"""Appendix table: validation core (C1): the stored references against an independent exact computation.

Usage: python3 tabA_validation.py RESULTS_DIR OUTPUT.tex
Input: experiment-repo `results/validation_summary.csv` (check, dataset, model, d, n_inst, stored_ref_kind, max_rel_l2, min_cap3,
share_cap3_ge_095, max_sign_err). Tabular only (booktabs); the report writes the title above it.
Three groups: core ("all inst.") = stored closed form / TreeSHAP references against full enumeration over all prepared instances (d <= 10); enum20 ("2^20 coal.") = stored German references against full 2^20 enumeration (6 instances; 3 for the German MLP); conv ("re-run") = the German MLP's stored converged
permutation reference against an independent re-run (155 instances): agreement of two estimates, not the error of an exact reference.
Reference kind "converged" = permutation estimate to convergence, not exact. Min Cap_3 is printed to three decimals.
"""
import sys
import pandas as pd
import style

res, out = sys.argv[1:3]
v = pd.read_csv(f"{res}/validation_summary.csv")
ck = {"core": "all inst.", "enum20": "$2^{20}$ coal.", "conv": "re-run"}
sci = lambda x: "0" if x == 0 else f"{x:.1e}".replace("e-0", r"\mathrm{e}{-").replace("e-", r"\mathrm{e}{-") + "}"
lines = [r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llrlrccc@{}}", r"\toprule",
         r"Check & Data, model & $d$ & stored reference & $n$ & max rel-$L_2$ & min $\mathrm{Cap}_3$ & max sign err. \\", r"\midrule"]
ref = {"converged_perm": "converged", "exact_enum": "enumeration", "exact_closed_form": "closed form", "exact_treeshap": "TreeSHAP"}
mi = list(style.MODEL_LABEL)
for chk in ("core", "enum20", "conv"):
    g = v[v.check == chk]
    g = g.iloc[sorted(range(len(g)), key=lambda i: (list(style.LEVEL_LABEL).index(g.dataset.iloc[i]), mi.index(g.model.iloc[i])))] \
        if chk != "core" else g
    for i, r in enumerate(g.itertuples()):
        lines.append(" & ".join([ck[chk] if i == 0 else "", f"{style.SHORT_LABEL[r.dataset]} {style.MODEL_LABEL[r.model]}", str(r.d),
                                 ref.get(r.stored_ref_kind, r.stored_ref_kind), str(r.n_inst), f"${sci(r.max_rel_l2)}$",
                                 f"{r.min_cap3:.3f}", f"{r.max_sign_err:.2f}"]) + r" \\")
    lines.append(r"\addlinespace")
lines[-1:] = [r"\bottomrule", r"\end{tabular}}"]
open(out, "w").write("\n".join(lines) + "\n")
