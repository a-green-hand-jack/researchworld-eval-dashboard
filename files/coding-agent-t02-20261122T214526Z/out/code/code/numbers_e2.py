# executed inside make_numbers.py
e2 = load("e2_lr_wd")
put("EtwoRuns", len(e2), "{:d}")
put("EtwoCensored", int((~e2.gen).sum()), "{:d}")
put("EtwoCensoredCells", int(len(pd.read_csv(os.path.join(TAB, "e2_cells_gen.csv")).query("n_gen < runs"))), "{:d}")
reg = pd.read_csv(os.path.join(TAB, "e2_regression.csv"))
for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("rho", "Rho")]:
    for coef, cn in [("lr", "Lr"), ("wd", "Wd"), ("d", "D")]:
        g = reg[(reg.response == resp) & (reg.coef == coef)].iloc[0]
        ci(f"EtwoReg{rn}{cn}", g.est, g.lo, g.hi)
gv = reg[(reg.response == "T_val") & (reg.coef == "d")].iloc[0]
put("EtwoRegValDRunLo", gv.run_lo); put("EtwoRegValDRunHi", gv.run_hi); put("EtwoRegSplits", int(gv.n_splits), "{:d}")
put("EtwoRegValRuns", int(reg[(reg.response == "T_val")].n_runs.iloc[0]), "{:d}")
regp = pd.read_csv(os.path.join(TAB, "e2_regression_prod.csv"))
g = regp[(regp.response == "T_val") & (regp.coef == "lr (at fixed lr*wd)")].iloc[0]; ci("EtwoProdValLr", g.est, g.lo, g.hi)
g = regp[(regp.response == "T_val") & (regp.coef == "lr*wd")].iloc[0]; ci("EtwoProdValProd", g.est, g.lo, g.hi)
imp = pd.read_csv(os.path.join(TAB, "e2_regression_Tval_imputed.csv")).set_index("coef")
ci("EtwoImpValD", imp.loc["d", "est"], imp.loc["d", "lo"], imp.loc["d", "hi"])
sv = pd.read_csv(os.path.join(TAB, "e2_scaling.csv"))
for kind, kn in [("const", "Const"), ("lr/d", "LrD"), ("lr/d, wd*d", "LrDWdD")]:
    for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("rho", "Rho")]:
        g = sv[(sv.kind == kind) & (sv.response == resp)].iloc[0]
        ci(f"EtwoScale{kn}{rn}", g.slope, g.lo, g.hi)
    put(f"EtwoScale{kn}Splits", int(sv[(sv.kind == kind) & (sv.response == "rho")].n_splits.iloc[0]), "{:d}")
pr = pd.read_csv(os.path.join(TAB, "e2_pooled_reference_slopes.csv")).set_index("response")
for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("delay", "Delay"), ("rho", "Rho")]:
    ci(f"EtwoPool{rn}", pr.loc[resp, "mean_slope"], pr.loc[resp, "lo"], pr.loc[resp, "hi"])
put("EtwoPoolSplits", int(pr.loc["T_val", "n_splits"]), "{:d}"); put("EtwoPoolSplitsTotal", int(pr.loc["T_val", "n_splits_total"]), "{:d}")
# T_train range across widths under lr ∝ 1/d (relative spread) and under the constant lr
s = sv[sv.d > 0]
for kind, kn in [("const", "Const"), ("lr/d", "LrD"), ("lr/d, wd*d", "LrDWdD")]:
    g = s[s.kind == kind]
    put(f"EtwoTtrainRatio{kn}", float(g.Ttrain_med.max() / g.Ttrain_med.min()), "{:.1f}")
    put(f"EtwoRhoSmall{kn}", float(g[g.d == 32].rho_med.iloc[0]), "{:.2f}")
    put(f"EtwoRhoBig{kn}", float(g[g.d == 256].rho_med.iloc[0]), "{:.2f}")
    put(f"EtwoTvalSmall{kn}", float(g[g.d == 32].Tval_med.iloc[0]), "{:.0f}")
    put(f"EtwoTvalBig{kn}", float(g[g.d == 256].Tval_med.iloc[0]), "{:.0f}")
rd = pd.read_csv(os.path.join(TAB, "e2_regression_delay.csv")).set_index("coef")
for coef, cn in [("lr", "Lr"), ("wd", "Wd"), ("d", "D")]:
    ci(f"EtwoRegDelay{cn}", rd.loc[coef, "est"], rd.loc[coef, "lo"], rd.loc[coef, "hi"])
for kind, kn in [("const", "Const"), ("lr/d", "LrD"), ("lr/d, wd*d", "LrDWdD")]:
    g = sv[(sv.kind == kind) & (sv.response == "delay")].iloc[0]
    ci(f"EtwoScale{kn}Delay", g.slope, g.lo, g.hi)
# prediction of the regression for the width slope under the two scalings (coefficients combine)
rg = pd.read_csv(os.path.join(TAB, "e2_regression.csv"))
cv = lambda r, c: float(rg[(rg.response == r) & (rg.coef == c)].est.iloc[0])
put("EtwoPredLrDVal", -cv("T_val", "lr") + cv("T_val", "d"), "{:.1f}")
put("EtwoPredLrDWdDVal", -cv("T_val", "lr") + cv("T_val", "wd") + cv("T_val", "d"), "{:.1f}")

put("EtwoPTwoReduction", 100 * (1 - abs(sv[(sv.kind == "lr/d") & (sv.response == "T_val")].slope.iloc[0]) / abs(sv[(sv.kind == "const") & (sv.response == "T_val")].slope.iloc[0])), "{:.0f}")
