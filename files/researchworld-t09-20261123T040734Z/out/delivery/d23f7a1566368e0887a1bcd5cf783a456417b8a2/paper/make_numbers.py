"""Writes paper/numbers.tex: every number quoted in the text, computed from results/summary/*.csv.
Run from the repository root:  python3 -I paper/make_numbers.py
A macro \\nXxx holds one formatted value; the text never types a result by hand."""
import numpy as np
import pandas as pd

S = "results/summary/"
M = {}


def put(name, val, fmt="{:.2f}"):
    name = "".join(chr(ord("a") + int(c)) if c.isdigit() else c for c in name)  # TeX names have no digits
    if isinstance(val, str):
        M[name] = val
    elif isinstance(val, (int, np.integer)):
        M[name] = f"{val:,}".replace(",", "\\,")
    else:
        s = fmt.format(val)
        M[name] = s.replace("-", "$-$")


def sci(x, k=1):
    m, e = f"{x:.{k}e}".split("e")
    return f"{m}\\times10^{{{int(e)}}}"


def pct(x, k=0):
    return f"{100 * x:.{k}f}"


def rd(df, **kw):
    for k, v in kw.items():
        df = df[df[k.replace("__", ".")] == v]
    return df


# ---- C1: variance follows leverage (e1, e1b) ------------------------------------------------
e1 = pd.read_csv(S + "e1.csv"); r = e1[e1.est == "REG-L"]
q = r.sd / r.sd_iid_pred
put("OneCells", len(r)); put("OneMed", q.median(), "{:.2f}"); put("OneMin", q.min()); put("OneMax", q.max())
put("OneCoverLo", pct(r.cover_iid.min()), "{}"); put("OneCoverHi", pct(r.cover_iid.max()), "{}")
put("OneCoverN", int(r.cover_iid.notna().sum()))
put("OneReps", int(r.n_rep.iloc[0]))
put("OneNLo", int(r["graph.n"].min())); put("OneNHi", int(r["graph.n"].max()))
put("OneDLo", int(r["graph.d"].min())); put("OneDHi", int(r["graph.d"].max()))
sw = r.groupby("graph.d").cover_sandwich.median()
for d in (5, 20, 40, 80):
    put(f"SwCov{d}", sw[d])
ratio = (r.se_sandwich / r.sd)
dn = r["graph.d"] ** 2 / r["graph.n"]
put("SwRatioLow", ratio[dn < 0.05].median())
e1b = pd.read_csv(S + "e1b.csv"); x = e1b[e1b.est == "REG-L"]; qb = x.sd / x.sd_iid_pred
put("OneBCells", len(x)); put("OneBMin", qb.min()); put("OneBMax", qb.max())
for g, nm in (("er", "ER"), ("ba", "BA"), ("sbm", "SBM"), ("ws", "WS")):
    y = x[(x["graph.kind"] == g) & (x["graph.d"] == 40) & (x["design.p"] == 0.5)]
    put(f"SwCov{nm}", y.cover_sandwich.iloc[0] if len(y) else float("nan"))

# ---- variance estimators as n grows (e9) and with the design only (e10) ---------------------
e9 = pd.read_csv(S + "e9.csv"); r9 = e9[e9.est == "REG-L"]
cols = {"iid": "cover_iid", "hc3": "cover_hc3", "sw": "cover_sandwich", "crve": "cover_crve", "rr": "cover_rerand"}
for k, c in cols.items():
    put(f"Nine{k}", r9[c].mean())
put("NineCells", len(r9)); put("NineReps", int(r9.n_rep.iloc[0]))
for n_ in (2000, 16000):
    y = r9[(r9["graph.d"] == 40) & (r9["graph.n"] == n_)]
    put(f"NineSwD40N{n_}", y.cover_sandwich.mean()); put(f"NineIidD40N{n_}", y.cover_iid.mean())
    put(f"NineIndD40N{n_}", y.n_indep.median(), "{:.1f}")
put("NineNmax", int(r9["graph.n"].max()))
e10 = pd.read_csv(S + "e10.csv"); r10 = e10[e10.est == "REG-L"]
put("TenCells", len(r10)); put("TenReps", int(r10.n_rep.iloc[0]))
for k, c in (("iid", "se_mean_iid"), ("hc3", "se_mean_hc3"), ("sw", "se_mean_sandwich"), ("rr", "se_mean_rerand")):
    col = c if c in r10 else "se_sandwich"
    rt = r10[col] / r10.sd
    put(f"Ten{k}", rt.median()); put(f"Ten{k}Lo", rt.quantile(.05)); put(f"Ten{k}Hi", rt.quantile(.95))
d40 = r10[r10["graph.d"] == 40]
put("TenSwD40", (d40.se_sandwich / d40.sd).median())

# ---- design-only variance when the residual is pure misfit (e15) ----------------------------
e15 = pd.read_csv(S + "h1b_e15.csv"); r15 = e15[(e15.est == "REG-L") & (e15["out.sigma"] == 0)]
mis = r15[r15["out.sigma_alpha"] == 0]; het = r15[r15["out.sigma_alpha"] > 0]
put("FifCells", len(mis)); put("FifN", int(mis["graph.n"].iloc[0])); put("FifReps", int(mis.n.iloc[0]))
for k, c in (("iid", "ratio_iid"), ("hc", "ratio_hc3"), ("sw", "ratio_sand2")):
    put(f"Fif{k}Lo", mis[c].min()); put(f"Fif{k}Hi", mis[c].max())
put("FifHetLo", het.ratio_iid.min()); put("FifHetHi", het.ratio_iid.max()); put("FifHetCells", len(het))
put("FifSdHi", mis.sd.max(), "{:.3f}"); put("FifBiasLo", -mis.bias.max()); put("FifBiasHi", -mis.bias.min())

# ---- C2: bias floor (e2, e2b) ---------------------------------------------------------------
e2 = pd.read_csv(S + "e2.csv"); r2 = e2[e2.est == "REG-L"]
put("TwoCells", len(r2)); put("TwoReps", int(r2.n_rep.iloc[0]))
put("TwoCorr", np.corrcoef(r2.bias, r2.bias_pred)[0, 1], "{:.4f}")
gap = (r2.bias - r2.bias_pred).abs()
put("TwoGapMed", gap.median(), "{:.3f}"); put("TwoGapMax", gap.max(), "{:.3f}")
z = (r2.bias - r2.bias_pred) / np.sqrt(r2.bias_se ** 2 + r2.bias_pred_se ** 2)
put("TwoZ2", pct((z.abs() > 2).mean(), 1), "{}"); put("TwoZ3", int((z.abs() > 3).sum()))
kp = r2[r2["out.kappa"] > 0]
put("TwoBiasShare", pct(((kp.bias ** 2) / (kp.rmse ** 2)).median()), "{}")
key = [c for c in e2.columns if c.startswith(("graph.", "out.", "design.")) or c == "tag"]
piv = e2.pivot_table(index=key, columns="est", values="rmse")
kk = piv[piv.index.get_level_values("out.kappa") > 0]
put("TwoBeatDM", pct((kk["REG-L"] < kk["DM"]).mean(), 1), "{}")
put("TwoBeatQ", pct((kk["REG-L"] < kk["REG-Q"]).mean()), "{}")
put("TwoBeatG", pct((kk["REG-L"] < kk["REG-G"]).mean()), "{}")
put("TwoOBeatL", pct((kk["REG-O"] < kk["REG-L"]).mean()), "{}")
put("TwoKappaCells", len(kk))
put("TwoQBeat", int((piv["REG-Q"] < piv["REG-L"]).sum()))
put("TwoQMaxRatio", (piv["REG-Q"] / piv["REG-L"]).max(), "{:.0f}")
for nm, g in kp.groupby("out.kappa"):
    pass
bmed = r2.groupby(r2["out.kappa"]).bias.apply(lambda s: s.abs().median())
b2 = pd.read_csv(S + "e2b.csv"); b2l = b2[b2.est == "REG-L"]
for sh in ("convex", "thresh"):
    y = b2l[b2l["out.shape"] == sh]
    put(f"TwoB{sh}Lo", y.bias.min()); put(f"TwoB{sh}Hi", y.bias.max())
    put(f"TwoB{sh}PLo", y.bias_pred.min(), "{:.3f}"); put(f"TwoB{sh}PHi", y.bias_pred.max(), "{:.3f}")
put("TwoBnLo", int(b2l["graph.n"].min())); put("TwoBnHi", int(b2l["graph.n"].max()))
put("TwoBReps", int(b2l.n_rep.iloc[0]))
hi = b2l[b2l["graph.n"] == b2l["graph.n"].max()]
sdq = b2[(b2.est == "REG-Q") & (b2["graph.n"] == b2["graph.n"].max()) & (b2["out.shape"] == "convex")].sd.mean() \
    / hi[hi["out.shape"] == "convex"].sd.mean()
put("TwoQSdRatio", sdq, "{:.1f}")
qt = b2[(b2.est == "REG-Q") & (b2["graph.n"] == b2["graph.n"].max()) & (b2["out.shape"] == "thresh")]
lt = hi[hi["out.shape"] == "thresh"]
put("TwoQBiasThresh", qt.bias.mean(), "{:+.1f}"); put("TwoLBiasThresh", lt.bias.mean())
ot = b2[(b2.est == "REG-O") & (b2["graph.n"] == b2["graph.n"].max())]
for sh in ("convex", "thresh"):
    put(f"TwoOSd{sh}", ot[ot["out.shape"] == sh].sd.mean() / hi[hi["out.shape"] == sh].sd.mean(), "{:.1f}")

# ---- C3: regression against HT, Hajek, DM (e3, e3c, c3_pairs) --------------------------------
e3 = pd.read_csv(S + "e3.csv")
ht = e3[(e3.est == "HT-exact") & (e3["design.p"] == 0.5)]
for d in (2, 5, 10, 20, 50):
    v = ht[ht["graph.d"] == d].rmse.median()
    put(f"HT{d}", v, "{:.2f}" if v < 1 else ("{:.0f}" if v < 100 else sci(v) if False else "{:.0f}"))
    if v >= 100:
        put(f"HT{d}", f"${sci(v)}$")
rl = e3[e3.est == "REG-L"]
lin = rl[(rl["out.kappa"] == 0.0)]
put("LinLo", lin.rmse.min()); put("LinHi", lin.rmse.max())
pr = pd.read_csv(S + "c3_pairs.csv")
put("PairN", len(pr[pr.competitor == "DM"]))
for comp, nm in (("DM", "DM"), ("H0", "HZero"), ("H-declared", "HDecl"), ("H-oracle", "HOrac"), ("REG-Q", "Q"), ("H0.25", "HQuarter")):
    y = pr[pr.competitor == comp]
    for o in ("win", "tie", "loss"):
        put(f"Pair{nm}{o}", int((y.outcome == o).sum()))
y = pr[(pr.competitor == "H-declared") & (pr.outcome == "loss")]
put("DeclLossAllThresh", "yes" if (y["shape"] == "thresh").all() and (y.p == 0.5).all() else "no", "{}")
th = e3[(e3["out.shape"] == "thresh") & (e3["out.kappa"] == 1.0) & (e3["design.p"] == 0.5)]
for d in (2, 5, 10, 20, 50):
    put(f"ThL{d}", th[(th.est == "REG-L") & (th["graph.d"] == d)].rmse.iloc[0])
    put(f"ThH{d}", th[(th.est == "HAJEK") & (th["graph.d"] == d)].rmse.iloc[0])
    put(f"ThDM{d}", th[(th.est == "DM") & (th["graph.d"] == d)].rmse.iloc[0])
put("ThR20", th[(th.est == "HAJEK-r0.25") & (th["graph.d"] == 20)].rmse.iloc[0])
thx = th[(th.est == "REG-L") & (th["graph.d"] >= 15)]
put("ThLLo", thx.rmse.min()); put("ThLHi", thx.rmse.max())
put("DMRmse", th[(th.est == "DM") & (th["graph.d"] == 20)].rmse.iloc[0])
put("E3Reps", int(e3.n_rep.iloc[0])); put("E3N", int(e3["graph.n"].iloc[0]))

# ---- C4: collapse (c4_variance, c4_bias_loo) --------------------------------------------------
cv = pd.read_csv(S + "c4_variance.csv"); hm = cv[cv.stat.str.startswith("harm")]
put("FourVarCells", int(hm[hm.family == "all"].n_cells.iloc[0]))
a = hm[hm.family == "all"].iloc[0]
put("FourVarR2", a.r2_identity); put("FourVarRho", a.spearman); put("FourVarMed", pct(a.median_abs_log_ratio, 1), "{}")
mn = cv[cv.stat == "mean"]
for f, nm in (("stanford3", "Stan"), ("egofb", "Ego"), ("er", "ER"), ("ba", "BA"), ("sbm", "SBM"), ("ws", "WS")):
    put(f"FourMeanR2{nm}", mn[mn.family == f].r2_identity.iloc[0], "{:.1f}" if nm in ("Stan", "Ego") else "{:.2f}")
    put(f"FourHmR2{nm}", hm[hm.family == f].r2_identity.iloc[0])
put("FourMeanSynMin", fmt="{:.3f}", val=min(mn[mn.family == f].r2_identity.iloc[0] for f in ("er", "ba", "sbm", "ws")))
put("FourMeanR2All", mn[mn.family == "all"].r2_identity.iloc[0])
lo = pd.read_csv(S + "c4_bias_loo.csv")
for resp, nm in (("thresh", "Th"), ("concave", "Cc")):
    for pred, tag in (("Z:harmonic", "Hm"), ("Z:mean", "Mean"), ("Z1:harmonic", "ZOne"), ("Z0:harmonic", "ZZero"), ("dhm,p", "DP")):
        y = lo[(lo.resp == resp) & (lo.predictor == pred)].iloc[0]
        put(f"Four{nm}{tag}", y.r2_heldout, "{:.2f}")
    y = lo[(lo.resp == resp) & (lo.predictor == "Z:harmonic")].iloc[0]
    put(f"Four{nm}Rho", y.spearman)
put("FourStanRmse", lo[(lo.resp == "thresh") & (lo.predictor == "Z:harmonic")].rmse_stanford3.iloc[0], "{:.3f}")
put("FourBiasSd", lo[(lo.resp == "thresh") & (lo.predictor == "Z:harmonic")].sd_bias_norm.iloc[0], "{:.3f}")

# ---- design levers (e5 GCR; e8 staggered) -----------------------------------------------------
e5 = pd.read_csv(S + "e5.csv"); r5 = e5[e5.est == "REG-L"]
for g, mu, nm in (("sbm", 0.8, "SbmHi"), ("er", np.nan, "Er")):
    for shp, w2, tag in (("thresh", np.nan, "Th"), ("convex", np.nan, "Cx")):
        y = r5[(r5["graph.kind"] == g) & (r5["out.shape"] == shp) & (r5["out.w2"].isna())]
        if g == "sbm":
            y = y[y["graph.kw.mu"] == mu]
        b = y[y["design.kind"] == "bern"].rmse.iloc[0]
        gc = y[(y["design.kind"] == "gcr") & (y.rho < 0.99)]
        put(f"Gcr{nm}{tag}B", b); put(f"Gcr{nm}{tag}G", gc.rmse.min())
        put(f"Gcr{nm}{tag}Res", gc.loc[gc.rmse.idxmin(), "design.res"], "{:g}")
        put(f"Gcr{nm}{tag}Rho", gc.loc[gc.rmse.idxmin(), "rho"])
y = r5[(r5["graph.kind"] == "sbm") & (r5["graph.kw.mu"] == 0.8) & (r5["out.shape"] == "thresh") & (r5["out.w2"].isna()) & (r5["design.kind"] == "gcr")]
put("GcrCoarse", y[y["design.res"] == 50].rmse.iloc[0])
e8 = pd.read_csv(S + "e8.csv")
t = e8[(e8.tag == "threshold") & (e8["graph.d"] == 10)]
for T in (2, 4, 8):
    put(f"StagBias{T}", t[(t.est == "STAG-REG") & (t["stag.T"] == T)].bias.iloc[0])
    put(f"RepBias{T}", t[(t.est == "REPEAT-REG") & (t["stag.T"] == T)].bias.iloc[0])
    put(f"StagDirSd{T}", t[(t.est == "STAG-direct") & (t["stag.T"] == T)].sd.iloc[0], "{:.3f}")
    put(f"RepSd{T}", t[(t.est == "REPEAT-REG") & (t["stag.T"] == T)].sd.iloc[0], "{:.3f}")

# ---- C6: diagnostic and interval (c6_*) -------------------------------------------------------
rk = pd.read_csv(S + "c6_rank.csv"); fl = pd.read_csv(S + "c6_flag.csv"); cvr = pd.read_csv(S + "c6_cover.csv")
au = pd.read_csv(S + "c6_auc_by_mech.csv")
cell = rk[rk.level == "cell"]
put("SixCells", int(cell[cell.group == "all"].n.iloc[0]))
for sc, nm in (("D1 extrapolation", "DOne"), ("D1 (REG-Q audited)", "DOneQ"), ("D2 family spread", "DTwo"), ("D3 curvature bound B", "DThree"),
               ("leverage iid-SE (baseline a)", "Lev"), ("corner distance Z (baseline b)", "Zc")):
    for grp, tg in (("all", "All"), ("concave", "Cc"), ("convex", "Cx"), ("thresh", "Th"), ("convex-2hop", "Hop")):
        y = cell[(cell.score == sc) & (cell.group == grp)]
        if len(y):
            put(f"Rk{nm}{tg}", y.spearman.iloc[0], "{:.2f}")
pre = fl[fl.rule.str.startswith("pre")]
put("FlagN", int(fl.n_cells.iloc[0])); put("FlagPos", int(fl.n_pos.iloc[0]))
put("FlagBase", fl.n_pos.iloc[0] / fl.n_cells.iloc[0])
for sc, nm in (("D1 extrapolation", "DOne"), ("D1 (REG-Q audited)", "DOneQ"), ("D2 family spread", "DTwo"), ("D3 curvature bound B", "DThree"),
               ("leverage iid-SE (baseline a)", "Lev"), ("corner distance Z (baseline b)", "Zc")):
    y = fl[fl.score == sc]
    put(f"Auc{nm}", y.auc.iloc[0]); put(f"Prec{nm}", y.precision.iloc[0])
    p_ = pre[pre.score == sc]
    if len(p_):
        put(f"PrePrec{nm}", p_.precision.iloc[0]); put(f"PreRec{nm}", p_.recall.iloc[0])
allc = cvr[cvr.by == "all"].set_index("interval")
for iv, nm in (("iid OLS", "Iid"), ("network sandwich", "Sw"), ("pairs bootstrap", "Boot"), ("Louvain block bootstrap", "Blk"),
               ("sandwich + B (pre-registered)", "B")):
    put(f"Cov{nm}", allc.loc[iv, "mean_coverage"]); put(f"Wid{nm}", allc.loc[iv, "mean_width"], "{:.1f}" if nm == "B" else "{:.2f}")
    put(f"Below{nm}", pct(allc.loc[iv, "frac_cells_below_0p90"]), "{}")
reg = cvr[cvr.by == "regime"].set_index(["group", "interval"])
wc = rk[rk.level.str.startswith("replicate (median")]
put("WithinMax", wc.spearman.max())
for g, nm in (("variance-dominated", "Var"), ("between", "Mid"), ("bias-dominated", "Bias")):
    put(f"Cells{nm}", int(reg.loc[(g, "iid OLS"), "n_cells"]))
    for iv, tg in (("iid OLS", "Iid"), ("network sandwich", "Sw"), ("pairs bootstrap", "Boot"), ("Louvain block bootstrap", "Blk"), ("sandwich + B (pre-registered)", "B")):
        put(f"Cov{nm}{tg}", reg.loc[(g, iv), "mean_coverage"])
mech = cvr[cvr.by == "mech"].set_index(["group", "interval"])
for tg, grp in (("In", ("linear", "convex", "concave")), ("Out", ("convex-2hop", "count", "thresh"))):
    for iv, nm in (("iid OLS", "Iid"), ("sandwich + B (pre-registered)", "B")):
        put(f"Cov{tg}{nm}", np.mean([mech.loc[(g, iv), "mean_coverage"] for g in grp]))
infl = allc[allc.index.str.startswith("iid SE x")]
put("InflK", float(infl.index[0].split("x")[1].split(" ")[0]), "{:.1f}"); put("InflCov", infl.mean_coverage.iloc[0])
infs = allc[allc.index.str.startswith("sandwich SE x")]
put("InflSwK", float(infs.index[0].split("x")[1].split(" ")[0]), "{:.0f}"); put("InflSwCov", infs.mean_coverage.iloc[0])
put("WidRatioIid", allc.loc["sandwich + B (pre-registered)", "mean_width"] / allc.loc["iid OLS", "mean_width"], "{:.0f}")
put("WidRatioSw", allc.loc["sandwich + B (pre-registered)", "mean_width"] / allc.loc["network sandwich", "mean_width"], "{:.0f}")
cb = pd.read_csv(S + "c6_B_vs_bias.csv")
cb = cb[cb.abs_bias > 0]
e7 = pd.read_csv(S + "e7.csv"); put("SixReps", int(e7.n_rep.iloc[0]))
cc = pd.read_csv(S + "c6_cover_cells.csv")
cb = pd.read_csv(S + "c6_B_vs_bias.csv").merge(cc[["_c", "regime", "cover_biasaware"]], on="_c")
cb = cb[cb.regime == "bias-dominated"]
put("BcoversBias", pct((cb.d3_B >= cb.abs_bias).mean()), "{}")
put("BRatioMed", cb.ratio.median(), "{:.1f}")
for m_, nm in (("convex", "Cx"), ("concave", "Cc"), ("count", "Ct"), ("thresh", "Th"), ("convex-2hop", "Hop")):
    y = cb[cb.mech == m_]
    put(f"BCovers{nm}", pct((y.d3_B >= y.abs_bias).mean()), "{}")
fails = cc[cc.cover_biasaware < 0.90]
put("BFailN", len(fails))
put("BFailHopTh", int(fails.mech.isin(["convex-2hop", "thresh"]).sum()))

for g_, nm in (("e1b", "EOneB"), ("e2b", "ETwoB"), ("e4", "EFour"), ("e5", "EFive"), ("e8", "EEight"), ("e3", "EThree")):
    t_ = pd.read_csv(S + g_ + ".csv"); t_ = t_[t_.est == ("REG-L" if g_ != "e8" else "DM")]
    put(nm + "Cells", len(t_)); put(nm + "Reps", int(t_.n_rep.max()))
# e11: the audit under graph cluster randomisation
c6 = pd.read_csv(S + "c6c_cells.csv"); c6["r"] = c6.abs_bias / c6.scale
cf = pd.read_csv(S + "c6c_flag.csv"); ca = pd.read_csv(S + "c6c_auc.csv"); cc = pd.read_csv(S + "c6c_cover.csv")
bp = pd.read_csv(S + "c6c_byp.csv")  # medians at matched design.p: the e11 grid is mostly p = .5
for g_, nm in (("e11", "Gc"), ("e7", "Bn")):
    x = c6[c6.grid == g_]
    put(nm + "Z", x.Z.median(), "{:.1f}"); put(nm + "Cells", len(x))
    put(nm + "Res", int(x.resolved.sum())); put(nm + "Pos", int(x.positive.sum()))
    for pp, k in ((0.25, "Q"), (0.5, "H")):
        put(nm + "Z" + k, bp[(bp.grid == g_) & (bp["design.p"] == pp)].median_Z.median(), "{:.1f}")
    for mech, k in (("convex", "Cx"), ("concave", "Cc"), ("convex-2hop", "Th"), ("thresh", "St")):
        y = bp[(bp.grid == g_) & (bp.mech == mech) & (bp["design.p"] == 0.25)].iloc[0]
        put(nm + "ZP" + k, y.median_Z, "{:.1f}")
        put(nm + "Bias" + k, y.median_rel_bias, "{:.3f}"); put(nm + "Share" + k, y.share_above_0p10, "{:.2f}")
    for sc, k in (("D1", "DOne"), ("D2", "DTwo")):
        q = cf[(cf.grid == g_) & (cf.score == sc)].iloc[0]
        put(nm + "Prec" + k, q.precision); put(nm + "Rec" + k, q.recall)
q = ca[(ca.grid == "e11") & (ca.group == "all")].iloc[0]
put("GcAucDOne", q["auc D1"]); put("GcAucDTwo", q["auc D2"]); put("GcAucDThree", q["auc D3"])
gp = c6[(c6.grid == "e11") & (c6.positive == 1)]
put("GcPosTwoHop", int((gp.mech == "convex-2hop").sum())); put("GcPosCx", int((gp.mech == "convex").sum()))
put("GcPosSt", int((gp.mech == "thresh").sum())); put("GcPosCount", int((gp.mech == "count").sum()))
put("GcPosN", int(cf[(cf.grid == "e11") & (cf.score == "D1")].n_pos.iloc[0]))
e11c = cc[cc.grid == "e11"]; e7c = cc[cc.grid == "e7"]
ba = e11c[e11c.interval == "biasaware"].set_index("cls"); ii = e11c[e11c.interval == "iid"].set_index("cls")
put("GcCovBAin", ba.loc["in-class", "mean_cover"]); put("GcCovBAout", ba.loc["out-of-class", "mean_cover"])
put("GcWidRatio", ba.loc["all", "mean_width"] / ii.loc["all", "mean_width"], "{:.0f}")
b7 = e7c[e7c.interval == "biasaware"].set_index("cls"); i7 = e7c[e7c.interval == "iid"].set_index("cls")
put("BnWidRatio", b7.loc["all", "mean_width"] / i7.loc["all", "mean_width"], "{:.0f}")
std = e11c[(e11c.interval != "biasaware") & (e11c.cls != "all")]
put("GcCovStdLo", std.mean_cover.min()); put("GcCovStdHi", std.mean_cover.max())
# e13: threshold location by relaxed-Hajek delta
mp = pd.read_csv(S + "c3b_map.csv")
put("ThMapCells", len(mp)); put("ThMapWin", int(mp.regl_wins_rule.sum())); put("ThMapLoss", int(mp.rule_wins_regl.sum()))
put("ThMapDM", int((mp.ratio_REGL_over_DM < 1).sum())); put("ThMapDMWorse", int((mp.ratio_REGL_over_DM > 1.05).sum()))
th = mp[mp.theta.notna()]
md = th.groupby(["design.p", "theta"]).ratio_REGL_over_rule.median()
put("ThMapWorst", md.max(), "{:.1f}"); put("ThMapWorstP", md.idxmax()[0]); put("ThMapWorstTh", md.idxmax()[1])
put("ThMapOrDlo", mp[mp["design.p"] == 0.5].oracle_delta.min()); put("ThMapOrDhi", mp[mp["design.p"] == 0.5].oracle_delta.max())
put("ThMapLossD", int(((mp.rule_wins_regl) & (mp["graph.d"] <= 10)).sum()))
# e14: fraction of the spillover recovered
gr = pd.read_csv(S + "gamma_recovered.csv")
def rec(st, sh, est): return gr[(gr.setting.isin(st)) & (gr["out.shape"] == sh) & (gr.est == est)].groupby("setting").recovered.median()
bs = ["ba", "er", "sbm"]
put("RecDMbern", rec(bs, "convex", "DM").abs().max()); put("RecLbernCx", rec(bs, "convex", "REG-L").median())
put("RecLbernThLo", rec(bs, "thresh", "REG-L").min(), "{:.1f}"); put("RecLbernThHi", rec(bs, "thresh", "REG-L").max(), "{:.1f}")
put("RecOth", rec(bs, "thresh", "REG-O").median())
put("RecDMgcrCx", rec(["sbm-gcr"], "convex", "DM").iloc[0]); put("RecDMgcrTh", rec(["sbm-gcr"], "thresh", "DM").iloc[0])
put("RecLgcr", rec(["sbm-gcr"], "convex", "REG-L").iloc[0])
gg = gr[gr.est.isin(["DM", "REG-L", "REG-Q", "REG-O"])].groupby(["setting", "out.shape", "est"]).recovered.agg(lambda v: v.max() - v.min())
put("RecSpread", gg.max())
put("GcReps", int(pd.read_csv(S + "e11.csv").n_rep.max())); put("ThMapReps", int(pd.read_csv(S + "e13.csv").n_rep.max()))
e14 = pd.read_csv(S + "e14.csv"); put("RecReps", int(e14.n_rep.max())); put("RecN", int(e14["graph.n"].iloc[0])); put("RecD", int(e14["graph.d"].iloc[0]))
# F7: how much of the bias collapse is p (r4_collapse), F15: exact worst-case bias B* (c7_bstar_*), frontier (r4_frontier)
rc = pd.read_csv(S + "r4_collapse.csv"); rc = rc[rc.subset == "all graphs"].set_index("shape")
for sh, k in (("concave", "Cc"), ("thresh", "Th")):
    put("Col" + k + "P", rc.loc[sh, "r2_p_only"]); put("Col" + k + "Part", rc.loc[sh, "partial_r2_dhm_given_p"])
put("ColCells", int(rc.n_cells.iloc[0]))
bc = pd.read_csv(S + "c7_bstar_cover.csv"); bl = pd.read_csv(S + "c7_bstar_loose.csv"); bsc = pd.read_csv(S + "c7_bstar_score.csv")
def bcv(g, cls, iv, col): return bc[(bc.grid == g) & (bc.cls == cls) & (bc.interval == iv)][col].iloc[0]
for g, nm in (("e7", "Bn"), ("e11", "Gc")):
    put(nm + "BsW", bcv(g, "in-class", "Bstar_Mhat", "width_ratio_iid"), "{:.1f}"); put(nm + "BcW", bcv(g, "in-class", "constB", "width_ratio_iid"), "{:.1f}")
    put(nm + "BsOut", bcv(g, "out-of-class", "Bstar_Mhat", "mean_cover"), "{:.2f}"); put(nm + "BcOut", bcv(g, "out-of-class", "constB", "mean_cover"), "{:.3f}")
    lo = bl[(bl.grid == g) & bl.bound.str.contains("cell mean")].iloc[0]
    put(nm + "BsLoose", lo.median_ratio, "{:.2f}"); put(nm + "BsLooseRes", lo.median_ratio_resolved, "{:.2f}"); put(nm + "BsViol", int(lo.violations_2se))
    for mech, k in (("convex", "Cx"), ("concave", "Cc")):
        put(nm + "Kap" + k, bsc[(bsc.grid == g) & (bsc.mech == mech)].rho_kint.iloc[0], "{:.2f}")
        put(nm + "KapZ" + k, bsc[(bsc.grid == g) & (bsc.mech == mech)].rho_Z.iloc[0], "{:.2f}")
hb = pd.read_csv(S + "c7_h10b_breakdown.csv"); hb = hb[hb.p.astype(str) == "all"].set_index("grid")
for g, nm in (("e7", "Bn"), ("e11", "Gc")):
    put(nm + "HbRatio", hb.loc[g, "median_Mb_over_Mstar"], "{:.1f}" if g == "e7" else "{:.0f}"); put(nm + "HbHat", hb.loc[g, "share_Mb_ge_Mhat"])
dtm = pd.read_csv(S + "c7_designtime_mech.csv").set_index("mech")
for mech, k in (("convex", "Cx"), ("concave", "Cc")):
    put("DtKap" + k, dtm.loc[mech, "rho_kint_absbias_bern_p_med"]); put("DtZ" + k, dtm.loc[mech, "rho_Z_absbias_bern_p_med"], "{:.1f}")
fr = pd.read_csv(S + "r4_frontier.csv").set_index("d")
for d_ in (5, 10, 20):
    put(f"Front{d_}", fr.loc[d_, "ht_over_biasaware_halfwidth"], "{:.1f}" if d_ == 5 else "{:.0f}")
put("RecCells", int((e14.est == "REG-L").sum()))
e16 = pd.read_csv(S + "e16.csv"); put("SixteenCells", int((e16.est == "REG-L").sum())); put("SixteenReps", int(e16.n_rep.max())); put("SixteenNmax", int(e16["graph.n"].max()))
h16 = pd.read_csv(S + "h1b_e16.csv"); h16 = h16[h16.est == "REG-L"];
put("SixteenIid", h16.ratio_iid.mean()); put("SixteenCov", e16[e16.est == "REG-L"].cover_iid.mean())
tg = np.array([0.05, 0.2, 1.0, 4.0]); h16["tg"] = tg[np.abs(np.log(h16.d2_over_n.values[:, None] / tg)).argmin(1)]
sw16 = h16.dropna(subset=["ratio_sand2"]).groupby("tg").ratio_sand2.mean()
g16 = h16.groupby("tg"); s16 = h16.dropna(subset=["ratio_sand2"]).groupby("tg")
for k_, t_ in zip("abcd", tg):
    put("SixTg" + k_, t_, "{:g}"); put("SixCells" + k_, int(g16.size().loc[t_])); put("SixInd" + k_, g16.n_indep.median().loc[t_], "{:.1f}")
    put("SixIid" + k_, g16.ratio_iid.mean().loc[t_]); put("SixSw" + k_, s16.ratio_sand2.mean().loc[t_])
put("SixteenSwHi", sw16.iloc[0]); put("SixteenSwLo", sw16.iloc[-1])
with open("paper/numbers.tex", "w") as f:
    f.write("% generated by paper/make_numbers.py from results/summary/*.csv; do not edit\n")
    for k, v in M.items():
        k = "".join(chr(ord("a") + int(c)) if c.isdigit() else c for c in k)
        f.write(f"\\newcommand{{\\n{k}}}{{{v}}}\n")
print(len(M), "macros")
