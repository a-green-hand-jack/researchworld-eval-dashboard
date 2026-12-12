"""Appendix tables for E7 (frontier caps), own leader, 28 targets of ranks 2-30 with known size:
tab_e7_caps: per board and rule, free caps vs C1 (no task above the best other score on it) vs C2 (no task above the best score among models no larger than the target):
share of targets feasible, median breadth K and depth with 95% CI. tab_e7_size: share of targets feasible under C2 by parent-size bucket.
Inputs: summary/e7/e7_cap_table_{olb_norm,olb_sub}.csv, e7_feasible_by_size_{olb_norm,olb_sub}.csv."""
import pandas as pd
from tabutil import *

HEAD = [" & \\multicolumn{2}{c}{free caps} & \\multicolumn{3}{c}{C1} & \\multicolumn{3}{c}{C2} \\\\", "\\cmidrule(lr){2-3}\\cmidrule(lr){4-6}\\cmidrule(lr){7-9}",
        "Rule & $K$ & depth & feasible & $K$ & depth [95\\% CI] & feasible & $K$ & depth [95\\% CI] \\\\"]
body = []
for bi, b in enumerate(["olb_norm", "olb_sub"]):
    d = pd.read_csv(f"{SUM}/e7/e7_cap_table_{b}.csv"); d = d[d["mode"] == "own"]
    if bi: body.append("\\addlinespace[3pt]")
    body.append(block(BN[b], 9))
    for r in RULES:
        c1 = d[(d.rule == r) & (d.cap == "C1")]; c2 = d[(d.rule == r) & (d.cap == "C2")]
        if c1.empty: continue
        c1, c2 = c1.iloc[0], c2.iloc[0]
        cell = lambda y: f"{num(y.feasible_share)} & {kf(y.K_med)} & {ci(y.depth_med, y.depth_lo, y.depth_hi)}"
        body.append(f"\\hspace{{0.6em}}{RN[r]} & {kf(c1.free_K_med)} & {big(c1.free_depth_med)} & {cell(c1)} & {cell(c2)} \\\\")
write("tab_e7_caps", HEAD, body, "lcccccccc", tabcolsep=2.4)

HEAD = [" & \\multicolumn{4}{c}{OLB-6: parent size} & \\multicolumn{4}{c}{OLB-40: parent size} \\\\", "\\cmidrule(lr){2-5}\\cmidrule(lr){6-9}",
        "Rule & $<$10B & 10--30B & 30--70B & $>$70B & $<$10B & 10--30B & 30--70B & $>$70B \\\\"]
body = []
sz = {b: pd.read_csv(f"{SUM}/e7/e7_feasible_by_size_{b}.csv") for b in ("olb_norm", "olb_sub")}
BK = ["<10B", "10-30B", "30-70B", ">70B"]
ns = {b: [int(sz[b][(sz[b]["mode"] == "own") & (sz[b].bucket == k)].n.iloc[0]) for k in BK] for b in sz}
body.append("targets ($n$) & " + " & ".join(str(n) for b in ("olb_norm", "olb_sub") for n in ns[b]) + " \\\\")
for r in RULES:
    cells = []
    for b in ("olb_norm", "olb_sub"):
        x = sz[b][(sz[b]["mode"] == "own") & (sz[b].rule == r)].set_index("bucket")
        cells += [num(x.loc[k].feasible_share) if k in x.index else NA for k in BK]
    body.append(f"{RN[r]} & " + " & ".join(cells) + " \\\\")
write("tab_e7_size", HEAD, body, "lcccccccc", tabcolsep=3)
