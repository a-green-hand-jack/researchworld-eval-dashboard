"""Appendix table tab_variants: agreement of the main price table with two slice variants of OLB-6 (flagged/merged models kept; raw accuracies instead of
normalised scores), own and common incumbents: Kendall tau and Spearman rho of the rule order (8 rules) for three quantities, and the cheapest and dearest rule
in the main table and in the variant. Input: summary/e1_variants/slice_agreement.csv. The variants' price tables are tab_price_variants."""
import pandas as pd
from tabutil import *

d = pd.read_csv(f"{SUM}/e1_variants/slice_agreement.csv")
Q = {"depth_free_med": "median depth", "K_free_med": "median breadth $K$", "targeting_mult_med": "uniform $\\div$ optimal"}
V = {"olb_norm_all": "flagged models kept", "olb_raw": "raw accuracies"}
nm = lambda r: RN.get(r, r)
HEAD = [" & & & \\multicolumn{2}{c}{rank agreement} & \\multicolumn{2}{c}{cheapest rule} & \\multicolumn{2}{c}{dearest rule} \\\\", "\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9}",
        "Incumbents & Variant & Quantity & Kendall $\\tau$ & Spearman $\\rho$ & main & variant & main & variant \\\\"]
body = []
for mo in ("own", "common"):
    for v in V:
        for q in Q:
            y = d[(d["mode"] == mo) & (d.variant == v) & (d.quantity == q)].iloc[0]
            body.append(f"{mo if q == 'depth_free_med' and v == 'olb_norm_all' else ''} & {V[v] if q == 'depth_free_med' else ''} & {Q[q]} & {num(y.kendall_tau)} & {num(y.spearman)} & "
                        f"{nm(y.cheapest_main)} & {nm(y.cheapest_variant)} & {nm(y.dearest_main)} & {nm(y.dearest_variant)} \\\\")
    if mo == "own": body.append("\\addlinespace[3pt]")
write("tab_variants", HEAD, body, "lllcccccc", tabcolsep=3)
