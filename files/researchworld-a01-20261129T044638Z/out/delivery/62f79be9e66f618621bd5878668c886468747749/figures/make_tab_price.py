"""Appendix tables tab_price (own leader), tab_price_common (common incumbents) and tab_price_variants (slice variants, own leader):
per board and rule, median breadth K and depth with 95% cluster CI at free caps, minimum feasible cap B*, share of targets infeasible at B = 2, 5, 10, 20,
and the depth of a uniform raise over the optimum (targeting multiplier). Lowest depth per board in bold.
Inputs: summary/e1_price_table.csv, e1_price_table_common.csv, e1_variants/e1_price_table.csv."""
import pandas as pd
from tabutil import *

HEAD = [" & $K$ & depth, points & $B^*$ & \\multicolumn{4}{c}{infeasible at $B=$} & uniform \\\\",
        "\\cmidrule(lr){5-8}", "Rule & (tasks) & [95\\% CI] & (points) & 2 & 5 & 10 & 20 & $\\div$ optimal \\\\"]


def make(csv, name, boards):
    d = pd.read_csv(f"{SUM}/{csv}"); body = []
    for bi, b in enumerate(boards):
        x = d[d.board == b].set_index("rule"); best = x.depth_free_med.min()
        if bi: body.append("\\addlinespace[3pt]")
        body.append(block(BN[b] + f", {int(x.n.iloc[0])} targets", 9))
        for r in RULES:
            if r not in x.index: continue
            y = x.loc[r]; dep = ci(y.depth_free_med, y.depth_free_lo, y.depth_free_hi)
            dep = bold(dep) if y.depth_free_med == best else dep
            body.append(f"\\hspace{{0.6em}}{RN[r]} & {kf(y.K_free_med)} & {dep} & {num(y.Bstar_med, 1)} & " +
                        " & ".join(num(y[f"share_infeasible@{c}"]) for c in (2, 5, 10, 20)) + f" & {big(y.targeting_mult_med)} \\\\")
    write(name, HEAD, body, "lcccccccc")


make("e1_price_table.csv", "tab_price", ["helm", "olb_norm", "olb_sub"])
make("e1_price_table_common.csv", "tab_price_common", ["helm", "olb_norm", "olb_sub"])
make("e1_variants/e1_price_table.csv", "tab_price_variants", ["olb_norm_all", "olb_raw"])
