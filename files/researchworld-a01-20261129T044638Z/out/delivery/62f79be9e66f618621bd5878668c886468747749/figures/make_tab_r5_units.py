"""Appendix table tab_r5_units (R5): does the price survive a change of unit? Per board and rule: Kendall tau between the per-target prices in points and in the unit
(sigma = per-task standard deviation, headroom = share of the distance to 100, squared points), and the share of targets for which 'rule cheaper than the mean' has the
same sign in points and in the unit. "rank in points" = position of the rule by median price among the rules (1 = cheapest).
Inputs: summary/r5_agreement.csv, r5_rule_ranks.csv."""
import pandas as pd
from tabutil import *

a = pd.read_csv(f"{SUM}/r5_agreement.csv"); rk = pd.read_csv(f"{SUM}/r5_rule_ranks.csv")
U = ["sigma", "headroom", "points_g2"]; UN = {"sigma": "$\\sigma$", "headroom": "headroom", "points_g2": "squared"}
HEAD = [" & rank in & \\multicolumn{3}{c}{Kendall $\\tau$ with points} & \\multicolumn{3}{c}{sign agreement} \\\\", "\\cmidrule(lr){3-5}\\cmidrule(lr){6-8}",
        "Rule & points & " + " & ".join(UN[u] for u in U) + " & " + " & ".join(UN[u] for u in U) + " \\\\"]
body = []
for bi, b in enumerate(["helm", "olb_norm", "olb_sub"]):
    if bi: body.append("\\addlinespace[3pt]")
    body.append(block(BN[b], 8))
    for r in RULES:
        x = a[(a.board == b) & (a.rule == r)].set_index("unit"); k = rk[(rk.board == b) & (rk.rule == r)]
        if x.empty and k.empty: continue
        tau = [num(x.loc[u].tau_vs_points) if u in x.index else NA for u in U]; sg = [num(x.loc[u].sign_agreement) if u in x.index else NA for u in U]
        body.append(f"\\hspace{{0.6em}}{RN[r]} & {num(k.iloc[0].points, 0) if not k.empty else NA} & " + " & ".join(tau) + " & " + " & ".join(sg) + " \\\\")
write("tab_r5_units", HEAD, body, "lccccccc")
