"""Appendix table tab_e5_strategies: naive developers against the exact optimum. For each board and rule: share of targets feasible under the exact solver,
and for the greedy task picker (raise to cap), the hardest-first and random pickers, the median ratio of their breadth K and depth to the exact optimum
over the targets where both are feasible; 'best amounts' = greedy's task set with the optimal amounts; uniform = raise every task by one amount.
Free caps above, B = 10 points below. Inputs: summary/e5_strategies.csv, e5_uniform_multiplier.csv."""
import pandas as pd
from tabutil import *

d = pd.read_csv(f"{SUM}/e5_strategies.csv"); u = pd.read_csv(f"{SUM}/e5_uniform_multiplier.csv").set_index(["board", "rule"])
HEAD = [" & exact & \\multicolumn{3}{c}{greedy to cap} & \\multicolumn{2}{c}{hardest first} & \\multicolumn{2}{c}{random} & uniform \\\\",
        "\\cmidrule(lr){3-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9}",
        "Rule & feasible & $K$ & depth & best amounts & $K$ & depth & $K$ & depth & depth \\\\"]
body = []
for cap, title in ((float("inf"), "Free caps (ratio to the exact optimum, median over targets)"), (10.0, "Cap $B=10$ points (ratio to the exact optimum, median over targets)")):
    if body: body.append("\\addlinespace[4pt]")
    body.append(block(title, 10))
    for b in ["helm", "olb_norm", "olb_sub"]:
        x = d[(d.board == b) & (d.B == cap)].set_index("rule")
        body.append(f"\\hspace{{0.3em}}{BN[b]} & & & & & & & & & \\\\")
        for r in RULES:
            if r not in x.index: continue
            y = x.loc[r]
            up = num(u.loc[(b, r)].uniform_over_optimal_med, 1) if cap == float("inf") else NA
            body.append(f"\\hspace{{1.2em}}{RN[r]} & {num(y.feasible_exact)} & {num(y.greedy_K_ratio_med)} & {num(y.greedy_depth_ratio_med, 1)} & "
                        f"{num(y.greedy_depth_with_best_amounts_ratio_med, 1)} & {num(y.hardest_K_ratio_med)} & {num(y.hardest_depth_ratio_med, 1)} & "
                        f"{num(y.random_K_ratio_med)} & {num(y.random_depth_ratio_med, 1)} & {up} \\\\")
write("tab_e5_strategies", HEAD, body, "lccccccccc", tabcolsep=2.6)
