"""Appendix table tab_e5 (experiment E5): naive developers against the exact plan on HELM at B=100.  Per rule and policy: median over targets of the
ratio of tasks touched and of points spent to the exact optimum at the same reach, the share of runs that end with the
target first, and the share of targets for which the policy touches the exact minimum number of tasks.  All numbers are read from analysis/e5_summary.csv; brackets are its bootstrap 95% intervals of the median ratio over targets.  Every policy reaches first place for every target (success = 1), so that column is left out.  Usage: tab_e5.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
from data import *
from style import rl
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None); B = 100.0
s = rd(res, os.path.join("analysis", "e5_summary.csv")); s = s[np.isclose(s.B, B)].set_index(["rule", "policy"])
POL = [("random", "random order"), ("lowest-first", "lowest first"), ("gain-greedy", "gain-greedy")]
RULES_ = ["mean", "median", "min", "plurality", "borda"]
L = [r"\begin{tabular}{@{}ll rr r@{}}", r"\toprule", r"rule & policy & tasks$\times$ & points$\times$ & exact $k$ (\%) \\", r"\midrule"]
assert (s.success == 1).all(), "success column is no longer constant: restore it"
ci = lambda v, lo, hi: f"{v:.1f} [{lo:.1f}, {hi:.1f}]"
rows = []
for i, r in enumerate(RULES_):
    for j, (p, pn) in enumerate(POL):
        x = s.loc[(r, p)]
        L.append((rl(r) if j == 0 else "") + f" & {pn} & {ci(x.med_k_ratio, x.med_k_ratio_lo, x.med_k_ratio_hi)} & {ci(x.med_depth_ratio, x.med_depth_ratio_lo, x.med_depth_ratio_hi)} & {100*x.share_exact_k:.0f} \\\\")
        rows.append(dict(rule=r, policy=p, n=int(x.n), med_k_ratio=x.med_k_ratio, med_depth_ratio=x.med_depth_ratio, k_lo=x.med_k_ratio_lo, k_hi=x.med_k_ratio_hi, depth_lo=x.med_depth_ratio_lo, depth_hi=x.med_depth_ratio_hi, success=x.success, share_exact_k=x.share_exact_k))
    if i < len(RULES_) - 1: L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_e5.tex"), "w").write("\n".join(L) + "\n")
pd.DataFrame(rows).to_csv(os.path.join(out, "tab_e5.csv"), index=False)
json.dump(provenance(res), open(os.path.join(out, "tab_e5.json"), "w"), indent=1)
