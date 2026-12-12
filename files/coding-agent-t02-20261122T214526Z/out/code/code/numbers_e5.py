# executed inside make_numbers.py
sl5 = pd.read_csv(os.path.join(TAB, "e5_pooled_slopes.csv")).set_index(["frac", "response"])
for frac, fn in [("pooled", "Pool"), ("0.50", "Half"), ("0.60", "Six"), ("0.70", "Seven")]:
    for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("rho", "Rho"), ("delay", "Delay")]:
        g = sl5.loc[(frac, resp)]
        ci(f"Efive{fn}Slope{rn}", g.mean_slope, g.lo, g.hi)
    put(f"Efive{fn}Splits", int(sl5.loc[(frac, "rho")].n_splits_used), "{:d}")
    put(f"Efive{fn}SplitsTotal", int(sl5.loc[(frac, "rho")].n_splits), "{:d}")
    put(f"Efive{fn}RhoPos", int(sl5.loc[(frac, "rho")].n_pos), "{:d}")
    put(f"Efive{fn}ValNeg", int(sl5.loc[(frac, "T_val")].n_neg), "{:d}")
bt5 = pd.read_csv(os.path.join(TAB, "e5_pooled_split_bootstrap.csv")).set_index("response")
for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("rho", "Rho")]:
    ci(f"EfiveBoot{rn}", bt5.loc[resp, "mean"], bt5.loc[resp, "lo"], bt5.loc[resp, "hi"])
c5 = pd.read_csv(os.path.join(TAB, "e5_pooled_cells.csv")).set_index(["frac", "d"])
for fr, fn in [(0.5, "Half"), (0.6, "Six"), (0.7, "Seven")]:
    for d, dn in [(24, "TwentyFour"), (64, "SixtyFour"), (256, "TwoFiftySix")]:
        put(f"Efive{fn}Ttrain{dn}", c5.loc[(fr, d), "Ttrain_med"], "{:.0f}")
        put(f"Efive{fn}Tval{dn}", c5.loc[(fr, d), "Tval_med"], "{:.0f}")
        put(f"Efive{fn}Rho{dn}", c5.loc[(fr, d), "rho_med"], "{:.2f}")
al5 = pd.read_csv(os.path.join(TAB, "e5_pooled_runs.csv"))
put("EfiveRuns", len(al5), "{:d}"); put("EfiveNonGen", int((~al5.gen).sum()), "{:d}")

put("EfivePoolValSD", "{:.2f}".format(float(sl5.loc[("pooled", "T_val")].sd_between_splits)), "{}")

ts = pd.read_csv(os.path.join(TAB, "e5_pooled_threshold_sensitivity.csv")).set_index(["thr", "response"])
for t_, tn in [(0.9, "Nine"), (0.95, "NineFive")]:
    for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("delay", "Delay"), ("rho", "Rho")]:
        g = ts.loc[(t_, resp)]; ci(f"EfiveThr{tn}{rn}", g.mean_slope, g.lo, g.hi)
wr = pd.read_csv(os.path.join(TAB, "e5_pooled_width_range.csv")).set_index(["widths", "response"])
for w, wn in [("d=32..256 (4 heads)", "FourHeads"), ("d=96..256", "Large")]:
    for resp, rn in [("T_train", "Train"), ("T_val", "Val"), ("delay", "Delay"), ("rho", "Rho")]:
        g = wr.loc[(w, resp)]; ci(f"EfiveRange{wn}{rn}", g.mean_slope, g.lo, g.hi)
