"""Numbers cited in the paper text, computed from results/tables/*.csv; writes tex/numbers.tex (one \\newcommand per number).
Run: python3 -I tex/paper_numbers.py results/tables tex/numbers.tex"""
import re, sys
import numpy as np, pandas as pd

tabdir, out = sys.argv[1], sys.argv[2]
T = lambda f: pd.read_csv(f"{tabdir}/{f}.csv")
M = {}


def put(name, val, fmt):
    """macro names are letters only: '_x' becomes 'X', digits are spelled out"""
    name = re.sub(r"_(.)", lambda m: m.group(1).upper(), name)
    for k, v in zip("0123456789", ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]):
        name = name.replace(k, v)
    M[name] = fmt.format(val)


def f(x, k=2):
    return f"{x:.{k}f}"


# ---------------------------------------------------------------- spine suites (ER, REG-L)
fr = []
for s in ["spineN", "spineD", "spineP", "spineK"]:
    d = T("spine_" + s); d["suite"] = s; fr.append(d)
D = pd.concat(fr)
D["n"] = D.graph.str.extract(r"n=(\d+)")[0].astype(float); D["d"] = D.graph.str.extract(r"d=(\d+)")[0].astype(float)
L = D[D.est == "L"].copy()
lin = L.rname.isin(["lin", "exp0"])
nl = L[~lin].copy()
nl["z"] = (nl.bias - nl.bias_pred) / nl.bias_se
put("repsSpine", int(L.R_x.max()), "{}")
put("nSpineCells", len(L), "{}"); put("nSpineNonlin", len(nl), "{}")
put("biasCorr", np.corrcoef(nl.bias, nl.bias_pred)[0, 1], "{:.4f}")
put("biasWithinTwo", 100 * (nl.z.abs() < 2).mean(), "{:.0f}")
put("biasWithinThree", 100 * (nl.z.abs() < 3).mean(), "{:.0f}")
put("biasMaxAbsDiff", (nl.bias - nl.bias_pred).abs().max(), "{:.3f}")
put("biasSignAgree", 100 * (np.sign(nl.bias) == np.sign(nl.bias_pred)).mean(), "{:.0f}")
put("linMaxAbsBias", L[lin].bias.abs().max(), "{:.3f}")
N = nl[(nl.suite == "spineN") & (nl.sig == 0.0)]
put("biasRangeN", N.groupby(["rname", "d"]).bias.agg(lambda x: x.max() - x.min()).max(), "{:.3f}")
put("nRangeLo", N.n.min(), "{:.0f}"); put("nRangeHi", N.n.max(), "{:.0f}")
Dd = nl[(nl.suite == "spineD") & (nl.rname == "conc") & (nl.sig == 0.0)].set_index("d")
put("biasConcDlo", Dd.bias.loc[8], "{:.2f}"); put("biasConcDhi", Dd.bias.loc[96], "{:.2f}")
put("biasConcDfour", Dd.bias.loc[4], "{:.2f}")
put("tangentConc", 0.5 / np.sqrt(0.5) - 1, "{:.2f}")      # pow 0.5, h'(p)=0.5 p^-1/2, secant 1, p=.5
P = D[(D.suite == "spineP") & (D.est == "L") & (D.rname == "conc") & (D.d == 8)].set_index("design_p")
put("biasPLo", P.bias.loc[0.1], "{:+.2f}"); put("biasPHi", P.bias.loc[0.9], "{:+.2f}")
put("biasPLoPred", P.bias_pred.loc[0.1], "{:+.2f}"); put("biasPHiPred", P.bias_pred.loc[0.9], "{:+.2f}")
# Q at p = 1/2 equals L (even terms cancel); away from 1/2 it is much worse
pq = D[(D.suite == "spineP") & (D.design_p == 0.5)]
w = pq.pivot_table(index="cell", columns="est", values="bias")
put("QminusLhalf", (w.Q - w.L).abs().max(), "{:.3f}")
q9 = D[(D.suite == "spineP") & (D.design_p == 0.9) & (D.rname == "conc") & (D.d == 32)].set_index("est")
put("nrmseQninth", q9.nrmse.loc["Q"], "{:.2f}"); put("nrmseLninth", q9.nrmse.loc["L"], "{:.2f}")
# variance
put("sdRatioLo", L.sd_ratio.min(), "{:.2f}"); put("sdRatioHi", L.sd_ratio.max(), "{:.2f}")
put("sdRatioMedian", L.sd_ratio.median(), "{:.2f}")
nl0 = nl[nl.sig == 0]
iid0 = (nl0.sd / nl0.sd_pred_iid)
put("iidSigZeroLo", iid0.min(), "{:.1f}"); put("iidSigZeroHi", iid0.max(), "{:.1f}")
iidp = (L[L.sig > 0].sd / L[L.sig > 0].sd_pred_iid)
put("iidSigPosLo", iidp.min(), "{:.2f}"); put("iidSigPosHi", iidp.max(), "{:.2f}")
# regime: bias larger than sd
nlp = nl[nl.sig > 0]
for s in [0.5, 1.0, 2.0]:
    g = nlp[(nlp.sig == s) & (nlp.suite == "spineD")]
    put(f"biasDomShare{str(s).replace('.', '')}", 100 * (g.bias_over_sd.abs() > 1).mean(), "{:.0f}")
g = nl[(nl.sig == 0)]
put("biasDomShareZero", 100 * (g.bias_over_sd.abs() > 1).mean(), "{:.0f}")
# error levels
Dd2 = D[(D.suite == "spineD") & (D.rname == "conc")]
r = Dd2[(Dd2.est == "L") & (Dd2.sig == 1.0)].set_index("d")
put("nrmseConcSigOneDlo", r.nrmse.loc[8], "{:.2f}"); put("nrmseConcSigOneDhi", r.nrmse.loc[96], "{:.2f}")
put("sdConcSigOneDlo", r.sd.loc[8], "{:.2f}"); put("sdConcSigOneDhi", r.sd.loc[96], "{:.2f}")
put("biasSdConcSigOneDlo", r.bias_over_sd.loc[8], "{:.1f}"); put("biasSdConcSigOneDhi", r.bias_over_sd.loc[96], "{:.1f}")
put("dmNrmse", D[(D.est == "DM")].nrmse.median(), "{:.2f}")
put("nrmseLmax", D[(D.est == "L") & (D.suite == "spineD")].nrmse.max(), "{:.2f}")

# ---------------------------------------------------------------- collapse
C = T("collapse_summary")
c = C.set_index(["group", "predictor"])
for fam in ["er", "rgg", "sbm", "ba", "ws", "stanford3", "ego"]:
    put(f"lev_{fam}", c.loc[(fam, "var_lev_th"), "sd_ratio_mean"], "{:.2f}")
    put(f"sand_{fam}", c.loc[(fam, "V_sand"), "sd_ratio_mean"], "{:.2f}")
    put(f"levmean_{fam}", c.loc[(fam, "var_lev_mean"), "sd_ratio_mean"], "{:.2f}")
    put(f"levharm_{fam}", c.loc[(fam, "var_lev_harm"), "sd_ratio_mean"], "{:.2f}")
put("sandAllSynMean", c.loc[("ALL_synthetic", "V_sand"), "sd_ratio_mean"], "{:.2f}")
put("sandAllSynSd", c.loc[("ALL_synthetic", "V_sand"), "sd_ratio_sd"], "{:.2f}")
put("sandAllRealMean", c.loc[("ALL_real", "V_sand"), "sd_ratio_mean"], "{:.2f}")
put("collapseNsyn", c.loc[("ALL_synthetic", "V_sand"), "n_cells"], "{:.0f}")
put("collapseNreal", c.loc[("ALL_real", "V_sand"), "n_cells"], "{:.0f}")
fit = C[C.predictor == "fit:L_th"].set_index("group")
put("fitSlope", fit.loc["synthetic", "slope"], "{:.2f}")
put("fitRsqSyn", fit.loc["synthetic", "r2"], "{:.2f}"); put("fitRsqReal", fit.loc["real_heldout", "r2"], "{:.2f}")
put("fitRmseSyn", fit.loc["synthetic", "log_var_rmse"], "{:.2f}"); put("fitRmseReal", fit.loc["real_heldout", "log_var_rmse"], "{:.2f}")
put("collBiasRmse", c.loc[("ALL_synthetic", "bias_projection"), "bias_err_rmse_over_S"], "{:.3f}")
put("collBiasRmseReal", c.loc[("ALL_real", "bias_projection"), "bias_err_rmse_over_S"], "{:.3f}")
put("collBiasWithin", 100 * c.loc[("ALL_synthetic", "bias_projection"), "share_within_2se"], "{:.0f}")
put("collBiasWithinReal", 100 * c.loc[("ALL_real", "bias_projection"), "share_within_2se"], "{:.0f}")

# ---------------------------------------------------------------- comparison with DM and design-based estimators
H = T("h3_spineD"); H["d"] = H.graph.str.extract(r"d=(\d+)")[0].astype(float)
hj25 = H[H.est == "HJ25"]; hj25 = hj25[hj25.d <= 32]
put("hjtwentyfiveMinRatio", hj25.ratio.replace([np.inf], np.nan).min(), "{:.1f}")
hj0 = H[(H.est == "HJ0") & (H.d <= 16)]
put("hjzeroMinRatioNoise", hj0[hj0.sig >= 0.5].ratio.min(), "{:.1f}")
kp = H[(H.est == "HJ0")].groupby("d").kept.mean()
put("hjzeroKeptTwelve", 100 * kp.loc[12.0], "{:.0f}"); put("hjzeroKeptSixteen", 100 * kp.loc[16.0], "{:.0f}")
put("hjzeroKeptTwentyfour", 100 * kp.loc[24.0], "{:.0f}")
kp0 = H[(H.est == "HT0")].groupby("d").kept.mean()
put("htzeroKeptSixteen", 100 * kp0.loc[16.0], "{:.0f}")
X = T("cells_cross"); lo = X[X.cell.str.startswith("cross.lo")].copy()
lo["d"] = lo.graph.str.extract(r"d=(\d+)")[0].astype(float)
cross = {}
for dd in [4, 8, 12]:
    vals = []
    for rn in ["conc", "conv"]:
        g = lo[(lo.d == dd) & (lo.rname == rn)].pivot_table(index="sig", columns="est", values="nrmse")
        diff = (g["HJ0"] - g["L"])
        s_ = diff.index.values; v = diff.values
        k = np.where(np.diff(np.sign(v)) != 0)[0]
        vals.append(np.interp(0, [v[k[0]], v[k[0] + 1]], [s_[k[0]], s_[k[0] + 1]]) if len(k) else np.nan)
    cross[dd] = vals
put("crossSigLo", np.nanmin([v for vs in cross.values() for v in vs]), "{:.2f}")
put("crossSigHi", np.nanmax([v for vs in cross.values() for v in vs]), "{:.2f}")
hi = X[X.cell.str.startswith("cross.hi")].copy()
hi["n"] = hi.graph.str.extract(r"n=(\d+)")[0].astype(float); hi["d"] = hi.graph.str.extract(r"d=(\d+)")[0].astype(float)
w = hi.pivot_table(index=["cell", "n", "d", "sig", "rname"], columns="est", values="rmse").reset_index()
w["lev"] = (1 + w.d) / w.n
worse = w[w.L > w.DM]
put("denseCells", len(w), "{}"); put("denseLworse", len(worse), "{}")
put("denseWorseMinLev", worse.lev.min(), "{:.2f}"); put("denseBetterMaxLev", w[w.L <= w.DM].lev.max(), "{:.2f}")
put("denseWorseMaxRatio", (worse.L / worse.DM).max(), "{:.1f}")
put("denseNminCells", int((w.n == 500).sum()), "{}")


# RMSE budget sqrt(B^2 + V_sand) against the measured RMSE of REG-L and the comparison with DM
Lc = X[X.est == "L"].set_index("cell"); Dc = X[X.est == "DM"].set_index("cell")
cc = Lc.join(Dc[["rmse"]], rsuffix="_dm"); cc["pred"] = np.sqrt(cc.V_sand + cc.bias_pred ** 2)
for pre, tag in [("cross.hi", "Hi"), ("cross.lo", "Lo")]:
    s_ = cc[cc.index.str.startswith(pre)]
    put(f"rmsePredN{tag}", len(s_), "{}")
    put(f"rmsePredAgree{tag}", int(((s_.pred < s_.rmse_dm) == (s_.rmse < s_.rmse_dm)).sum()), "{}")
    put(f"rmsePredErr{tag}", 100 * np.sqrt(np.mean(np.log(s_.rmse / s_.pred) ** 2)), "{:.0f}")

put("rmsePredNTot", int(M["rmsePredNHi"]) + int(M["rmsePredNLo"]), "{}")
put("rmsePredAgreeTot", int(M["rmsePredAgreeHi"]) + int(M["rmsePredAgreeLo"]), "{}")
put("sdRatioDevPct", 100 * max(abs(L.sd_ratio.min() - 1), abs(L.sd_ratio.max() - 1)), "{:.0f}")

# ---------------------------------------------------------------- stress
S = T("stress_summary"); m = S[S.block == "mech"].pivot_table(index="scen", columns="est", values="nrmse")
put("nMech", len(m), "{}")
put("mechLbetterDM", int((m.L < m.DM).sum()), "{}")
put("mechThreshL", m.loc["thresh", "L"], "{:.2f}"); put("mechThreshDM", m.loc["thresh", "DM"], "{:.2f}"); put("mechThreshHJ", m.loc["thresh", "HJ25"], "{:.2f}")
put("mechThreshO", m.loc["thresh", "O"], "{:.2f}")
put("mechPeerEightL", m.loc["peer8", "L"], "{:.2f}"); put("mechPeerEightDM", m.loc["peer8", "DM"], "{:.2f}")
mb = S[S.block == "mech"].pivot_table(index="scen", columns="est", values="bias")
put("mechThreshBias", mb.loc["thresh", "L"], "{:+.2f}")
put("mechPeerEightBiasL", mb.loc["peer8", "L"], "{:+.2f}"); put("mechPeerEightBiasDM", mb.loc["peer8", "DM"], "{:+.2f}")
put("mechHJbeatsL", int((m.HJ25 < m.L).sum()), "{}")
mp = S[S.block == "map"]
l = mp[mp.est == "L"].pivot_table(index="w2", columns="q", values="nrmse")
dmm = mp[mp.est == "DM"].pivot_table(index="w2", columns="q", values="nrmse")
lb = mp[mp.est == "L"].pivot_table(index="w2", columns="q", values="bias")
put("mapBase", l.loc[0.0, 0.0], "{:.2f}"); put("mapW1", l.loc[1.0, 0.0], "{:.2f}"); put("mapW1DM", dmm.loc[1.0, 0.0], "{:.2f}")
put("mapQ40", l.loc[0.0, 0.4], "{:.2f}"); put("mapW05", l.loc[0.5, 0.0], "{:.2f}")
put("mapBiasW1", lb.loc[1.0, 0.0], "{:.2f}"); put("mapBiasBase", lb.loc[0.0, 0.0], "{:.2f}"); put("mapBiasQ40", lb.loc[0.0, 0.4], "{:.2f}")

# ---------------------------------------------------------------- diagnostic and intervals
E = T("diag_eval"); e = E[(E.fam == "all") & (E.t == 0.1)].set_index(["pop", "score"])
for sc in ["ev", "bound_c", "sqrtL", "spread"]:
    put(f"diag_sp_{sc}", e.loc[("in_model", sc), "spearman"], "{:.2f}")
    put(f"diag_auc_{sc}", e.loc[("in_model", sc), "auc"], "{:.2f}")
    put(f"diagF_sp_{sc}", e.loc[("failure", sc), "spearman"], "{:+.2f}")
put("diag_flag_ev", 100 * e.loc[("in_model", "ev"), "flag_rate"], "{:.0f}")
put("diag_prev", 100 * e.loc[("in_model", "ev"), "prevalence"], "{:.0f}")
put("diag_nin", e.loc[("in_model", "ev"), "n"], "{:.0f}"); put("diag_nfail", e.loc[("failure", "ev"), "n"], "{:.0f}")
ph = T("diag_posthoc").set_index("pop")
put("diagPostSigned", ph.loc["in_model", "sp_signed"], "{:.2f}"); put("diagPostSignedFail", ph.loc["failure", "sp_signed"], "{:+.2f}")
put("diagNoiseOverSd", ph.loc["in_model", "med_se_over_sd_tau"], "{:.1f}")
put("diagBiasGtSe", 100 * ph.loc["in_model", "share_bias_gt_se"], "{:.0f}")
Cv = T("coverage"); Cv["syn"] = Cv.graph.str.startswith(("er", "sbm"))
g = Cv.groupby(["syn", "interval"]).agg(cov=("coverage", "mean"), covc=("coverage_centred", "mean"), w=("width", "mean"))
for syn, tag in [(True, "Syn"), (False, "Real")]:
    for iv, nm in [("L_iid", "Iid"), ("L_hc", "Hc"), ("L_boot_norm", "Boot"), ("L_bias_aware_declared", "BaDecl"), ("L_bias_aware_est", "BaEst"), ("O_hc", "OHc")]:
        put(f"cov{tag}{nm}", 100 * g.loc[(syn, iv), "cov"], "{:.0f}")
        put(f"width{tag}{nm}", g.loc[(syn, iv), "w"], "{:.2f}")
    put(f"covc{tag}Hc", 100 * g.loc[(syn, "L_hc"), "covc"], "{:.0f}")
    put(f"covc{tag}Boot", 100 * g.loc[(syn, "L_boot_norm"), "covc"], "{:.0f}")
    put(f"widthRatio{tag}Decl", g.loc[(syn, "L_bias_aware_declared"), "w"] / g.loc[(syn, "L_hc"), "w"], "{:.1f}")
    put(f"widthRatio{tag}Est", g.loc[(syn, "L_bias_aware_est"), "w"] / g.loc[(syn, "L_hc"), "w"], "{:.1f}")
Sy = Cv[Cv.syn].copy()
Sy["n"] = Sy.graph.str.extract(r"n=(\d+)")[0].astype(int); Sy["d"] = Sy.graph.str.extract(r"d=(\d+)")[0].astype(int)
Sy["nl"] = ~Sy.rname.isin(["lin", "exp0"])
H = Sy[Sy.interval == "L_hc"]
for n, nm in [(1000, "One"), (4000, "Four"), (16000, "Sixteen")]:
    put(f"covHcNl{nm}", 100 * H[H.nl & (H.n == n)].coverage.mean(), "{:.0f}")
    put(f"covHcLin{nm}", 100 * H[~H.nl & (H.n == n)].coverage.mean(), "{:.0f}")
put("covHcNlAll", 100 * H[H.nl].coverage.mean(), "{:.0f}"); put("covHcLinAll", 100 * H[~H.nl].coverage.mean(), "{:.0f}")
for iv, nm in [("L_iid", "Iid"), ("L_boot_norm", "Boot")]:
    Hi = Sy[Sy.interval == iv]
    put(f"cov{nm}NlAll", 100 * Hi[Hi.nl].coverage.mean(), "{:.0f}"); put(f"cov{nm}LinAll", 100 * Hi[~Hi.nl].coverage.mean(), "{:.0f}")
put("nCovNl", int(H.nl.sum()), "{}"); put("nCovLin", int((~H.nl).sum()), "{}")
Be = Sy[(Sy.interval == "L_bias_aware_est") & (Sy.d == 32) & (Sy.n == 16000) & (Sy.sig == 0.5)]
put("covBaEstBadLo", 100 * Be.coverage.min(), "{:.0f}"); put("covBaEstBadHi", 100 * Be[Be.rname == "conc"].coverage.max(), "{:.0f}")
Be2 = Sy[(Sy.interval == "L_bias_aware_est") & (Sy.d == 32) & (Sy.rname == "conc") & (((Sy.n == 16000) & (Sy.sig == 1.0)) | ((Sy.n == 4000) & (Sy.sig == 0.5)))]
put("covBaEstMidLo", 100 * Be2.coverage.min(), "{:.0f}"); put("covBaEstMidHi", 100 * Be2.coverage.max(), "{:.0f}")
Bo = Sy[Sy.interval == "L_bias_aware_est"]
put("covBaEstOtherMin", 100 * Bo[~((Bo.d == 32) & (Bo.rname == "conc") & (Bo.n >= 4000) & (Bo.sig <= 1.0))].coverage.min(), "{:.0f}")
put("covNsyn", int((Cv[Cv.interval == "L_hc"].syn).sum()), "{}"); put("covNreal", int((~Cv[Cv.interval == "L_hc"].syn).sum()), "{}")

# ---------------------------------------------------------------- designs, rollouts, learners (appendix)
G = T("gcr_summary"); g = G[(G.est == "L") & (G.res > 0)]
gm = g.groupby("graph").rmse_ratio.median()
for key, nm in [("rgg:n=4000,d=16", "rgg"), ("ws:n=4000,k=16,b=0.1", "ws"), ("ego", "ego"), ("er:n=4000,d=16", "er"),
                ("sbm:n=4000,k=40,d=16,r=1000", "sbmStrong"), ("sbm:n=4000,k=40,d=16,r=10", "sbmWeak")]:
    put(f"gcr_{nm}", gm.loc[key], "{:.2f}")
put("gcr_stanFullMax", g[g.graph == "stanford3"].rmse_ratio.max(), "{:.1f}"); put("gcr_stanFullMin", g[g.graph == "stanford3"].rmse_ratio.min(), "{:.2f}")
Tn = T("tangent_summary"); t = Tn[(Tn.sig == 1.0) & (Tn.d == 8) & (Tn.rname == "conc") & (Tn["T"] == 11)].pivot_table(index="design", columns="est", values="bias")
put("tanPooledStag", t.loc["stag", "L"], "{:.2f}"); put("tanRepBern", t.loc["bern_rep", "L"], "{:.2f}"); put("tanTanStag", t.loc["stag", "TAN"], "{:.2f}")
tr = Tn[(Tn.sig == 1.0) & (Tn["T"] == 11) & (Tn.design.isin(["stag", "bern_pvar"])) & (Tn.est == "L")].ratio_rep
put("tanRatioLo", tr.min(), "{:.2f}"); put("tanRatioHi", tr.max(), "{:.2f}")
Ln = T("cells_learners"); Ln["resp"] = Ln.cell.str.extract(r"learners2?\.[a-z0-9]+\.([a-z0-9_]+)\.s")[0]
lw = Ln.pivot_table(index=["graph", "resp", "sig"], columns="est", values="nrmse")
put("lrnCells", len(lw), "{}")
put("lrnGBMworseL", int((lw.GBM > lw.L).sum()), "{}"); put("lrnGCNworseL", int((lw.GCN2 > lw.L).sum()), "{}")
for e_ in ["GBM", "RF", "GCN1", "GCN2", "SEL_bic", "SEL_lasso"]:
    put(f"lrnWorse{e_.replace('_', '')}", int((lw[e_] > lw.L).sum()), "{}")
th = lw.xs("thresh", level="resp")
put("lrnThreshCells", len(th), "{}")
for e_ in ["GBM", "RF", "GCN1", "GCN2"]:
    put(f"lrnThreshBeat{e_}", int((th[e_] < th.L).sum()), "{}")
put("lrnThreshRatioGBM", (th.GBM / th.L).median(), "{:.2f}"); put("lrnThreshRatioRF", (th.RF / th.L).median(), "{:.2f}")
put("lrnThreshOMin", th.O.min(), "{:.2f}"); put("lrnThreshOMax", th.O.max(), "{:.2f}")
put("lrnThreshL", th.L.median(), "{:.2f}")
# ---------------------------------------------------------------- version 2: exposed-unit rule, designs, data-side s.e.
hs = T("h3_summary").set_index(["group", "fam"])
ho = hs.loc[("held-out", "ALL")]; ins = hs.loc[("in-sample", "ALL")]
put("hoCells", int(ho.cells), "{}"); put("hoDecisive", int(ho.decisive), "{}"); put("hoTies", int(ho.ties), "{}")
put("hoAcc", 100 * ho.accuracy, "{:.1f}")
put("hoBaseAcc", 100 * (1 - ho.hajek_wins_meas / ho.decisive), "{:.1f}"); put("hoBaseRight", int(ho.decisive - ho.hajek_wins_meas), "{}")
put("hoAccMinFam", 100 * hs.loc["held-out"].accuracy.drop("ALL").min(), "{:.0f}")
put("hoAccNonborder", 100 * ho.accuracy_nonborderline, "{:.1f}")
put("hoAccGain", 100 * ho.accuracy - 100 * (1 - ho.hajek_wins_meas / ho.decisive), "{:.0f}"); put("insAccGain", 100 * ins.accuracy - 100 * (1 - ins.hajek_wins_meas / ins.decisive), "{:.0f}"); put("insCells", int(ins.cells), "{}")
put("insAcc", 100 * ins.accuracy, "{:.1f}"); put("insBaseAcc", 100 * (1 - ins.hajek_wins_meas / ins.decisive), "{:.1f}")
put("hoSlope", ho.slope_logratio, "{:.2f}"); put("hoIntercept", ho.intercept_logratio, "{:.2f}"); put("hoFactor", np.exp(ho.intercept_logratio), "{:.0f}")
put("hoNdef", int(ho.n_def50), "{}"); put("hoRsq", ho.r2_logratio, "{:.2f}")
rp = T("h3_rprime").set_index(["group", "family", "rule"])
hd_ = rp.loc[("held-out", "ALL", "H3' declared")]
put("hoPredHajek", int(hd_.pred_hajek), "{}"); put("hoFalsePos", int(hd_.false_pos), "{}"); put("hoFalseNeg", int(hd_.false_neg), "{}")
put("hoTruePos", int(hd_.true_pos), "{}")
put("hoPrecision", 100 * hd_.true_pos / hd_.pred_hajek, "{:.0f}")
rr = rp.loc[("in-sample", "ALL", "R'")]
put("rprimeAcc", 100 * rr.accuracy, "{:.1f}"); put("rprimeFalsePos", int(rr.false_pos), "{}"); put("rprimeFalseNeg", int(rr.false_neg), "{}")
put("hoRprimeAcc", 100 * rp.loc[("held-out", "ALL", "R'")].accuracy, "{:.1f}")
hp = T("h3_practical").set_index("fam").loc["ALL"]
put("practRuleWins", int(hp.rule_wins), "{}"); put("practOracleWins", int(hp.oracle_wins), "{}"); put("practMedRatio", hp.median_ratio_rule, "{:.1f}")
hr = T("h3_regime"); hr = hr[hr.group == "held-out"]
# designs: bias predictor without fitting, effects, corner mass
h9s = T("h9_summary")
bp = h9s[(h9s.part == "i_bias_prediction") & (h9s.des == "cbern")].set_index("est")
put("hnineCells", int(bp.loc["L", "cells"]), "{}")
put("hnineSlopeL", bp.loc["L", "slope"], "{:.2f}"); put("hnineSlopeQ", bp.loc["Q", "slope"], "{:.2f}")
put("hnineRsqL", bp.loc["L", "r2"], "{:.3f}"); put("hnineRsqQ", bp.loc["Q", "r2"], "{:.3f}")
put("hnineWithinL", 100 * bp.loc["L", "share_within"], "{:.0f}"); put("hnineWithinQ", 100 * bp.loc["Q", "share_within"], "{:.0f}")
ef = h9s[(h9s.part == "ii_iii_vs_bernoulli") & (h9s.est == "L")].set_index("des")
put("hnineBiasCells", int(ef.loc["cbern", "cells_bias_bern_gt_0p1"]), "{}")
put("hnineBiasDown", 100 * ef.loc["cbern", "share_bias_reduced_3se"], "{:.0f}")
put("hnineRelRed", 100 * ef.loc["cbern", "median_rel_reduction"], "{:.0f}")
put("hnineRmseBetter", 100 * ef.loc["cbern", "share_rmse_improves"], "{:.0f}"); put("hnineRmseWorse", 100 * ef.loc["cbern", "share_rmse_worse"], "{:.0f}")
put("hnineGcrRed", 100 * ef.loc["gcr", "median_rel_reduction"], "{:.0f}")
hz = T("h9z_summary")
def hz_(part, est, sub):
    return hz[(hz.part == part) & (hz.est == est) & (hz.subset == sub)].iloc[0]
put("hzCells", 144, "{}")
sp = hz_("H1_pooled_spearman", "L", "all graphs"); put("hzSpearman", sp.value, "{:.2f}"); put("hzSpearmanN", int(sp.n), "{}")
ci = hz_("H1_pooled_spearman_ci", "L", "all graphs (cluster bootstrap over groups)").extra
put("hzSpearmanCI", ci.replace("95% ", "").replace("[", "").replace("]", "").replace(", ", "--"), "{}")
put("hzSpearmanQ", hz_("H1_pooled_spearman", "Q", "all graphs").value, "{:.2f}")
ho_ = hz_("H1_order", "L", "groups with |bias_Bern| > .1"); put("hzOrderGroups", int(ho_.n), "{}"); put("hzOrderFull", int(round(ho_.value * ho_.n)), "{}")
put("hzDevSpearman", T("corner_dev_summary").query("part=='D1_reduction_vs_rho' and est=='L' and subset=='pooled'").spearman.iloc[0], "{:.2f}")
put("hzDevN", int(T("corner_dev_summary").query("part=='D1_reduction_vs_rho' and est=='L' and subset=='pooled'").cells.iloc[0]), "{}")
er_ = hz_("H2_ER_rmse_improves", "L", "all"); put("hzErBetter", int(er_.value), "{}"); put("hzErWorse", int(er_.extra.split()[1]), "{}")
put("hzErThreshBetter", int(hz_("H2_ER_rmse_improves", "L", "response thresh").value), "{}")
put("hzPurityCorr", hz_("D2_rmse_ratio_vs_purity", "L", "all held-out").value, "{:.2f}")
put("hzKCorr", hz_("D2_rmse_ratio_vs_K", "L", "all held-out").value, "{:.2f}")
bpz = hz[(hz.part == "H4_bias_prediction") & (hz.est == "L") & (hz.subset == "all")].iloc[0]
put("hzSlopeL", bpz.value, "{:.2f}"); put("hzWithinL", 100 * float(bpz.extra.split("share within tol ")[1].split(";")[0]), "{:.0f}")
bpq = hz[(hz.part == "H4_bias_prediction") & (hz.est == "Q") & (hz.subset == "all")].iloc[0]
put("hzSlopeQ", bpq.value, "{:.2f}"); put("hzWithinQ", 100 * float(bpq.extra.split("share within tol ")[1].split(";")[0]), "{:.0f}")
put("hzRsqL", float(bpz.extra.split("R2 ")[1].split(";")[0]), "{:.3f}")
for nm, key in [("Iid", "iid_L"), ("Hc", "hc_L"), ("Cr", "cr_L"), ("Boot", "boot_L")]:
    for dn, dk in [("All", "all"), ("Bern", "design bern"), ("Cbern", "design cbern"), ("Ctwo", "design ctwo"), ("Gcr", "design gcr")]:
        put(f"seRatio{nm}{dn}", hz[(hz.part == "H4_se_ratio") & (hz.est == key) & (hz.subset == dk)].value.iloc[0], "{:.2f}")
put("seRatioCrMin", float(hz[(hz.part == "H4_se_ratio") & (hz.est == "cr_L") & (hz.subset == "all")].extra.iloc[0].split("min ")[1].split()[0]), "{:.2f}")
hg = hz[hz.part == "H3_gcr_lowest_rmse"]
put("hzGcrLowestHigh", int(hg[hg.subset.str.startswith(("ego", "sbmr150"))].value.sum()), "{}")
hg_ = hg.assign(g=hg.subset.str.split().str[0]).groupby("g").value.sum()
put("hzGcrLowestGraphs", int((hg_ == 6).sum()), "{}"); put("hzGcrLowestCells", int(hg_.sum()), "{}"); put("hzGraphs", len(hg_), "{}"); put("hzCellsAll", 6 * len(hg_), "{}")
hmed = T("h9z_effects"); hmed = hmed[(hmed.est == "L") & (hmed.des == "gcr")].groupby("graph").rmse_ratio.median()
put("hzGcrMedEgo", hmed["ego"], "{:.2f}"); put("hzGcrMedFewK", hmed["sbm:n=4000,k=50,d=16,r=20"], "{:.2f}")
hzf = T("h9z_effects"); hzf = hzf[(hzf.est == "L") & (hzf.des == "gcr") & hzf.graph.isin(["ego"])]
put("hzEgoGcrRmseLo", hzf.rmse_ratio.min(), "{:.2f}"); put("hzEgoGcrRmseHi", hzf.rmse_ratio.max(), "{:.2f}")
hzs = T("h9z_effects"); hzs = hzs[(hzs.est == "L") & (hzs.des == "gcr") & hzs.graph.str.contains("sbm") & hzs.cell.str.contains("r150|sbmr150|150")]
put("hzSbmGcrRmseLo", hzs.rmse_ratio.min() if len(hzs) else float("nan"), "{:.2f}"); put("hzSbmGcrRmseHi", hzs.rmse_ratio.max() if len(hzs) else float("nan"), "{:.2f}")
ey = T("h9y_effects"); ey = ey[ey.est == "L"]
pw = ey.pivot_table(index=["graph", "rname", "sig", "width", "res"], columns="des", values=["rmse", "sd"]).dropna()
put("twoPointPairs", len(pw), "{}"); put("twoPointBetter", int((pw[("rmse", "ctwo")] < pw[("rmse", "cbern")]).sum()), "{}")
put("twoPointSdRatio", (pw[("sd", "ctwo")] / pw[("sd", "cbern")]).median(), "{:.2f}")
ez = T("h9z_effects"); ez = ez[(ez.est == "L") & (ez.des == "gcr")]
for rn in ["conc", "conv", "thresh"]:
    r_ = ez[(ez.rname == rn) & ez.graph.str.startswith("er")].rel_reduction
    put(f"erGcrRed{rn.capitalize()}Lo", 100 * r_.min(), "{:.0f}"); put(f"erGcrRed{rn.capitalize()}Hi", 100 * r_.max(), "{:.0f}")
ee = T("h9z_effects"); ee = ee[(ee.est == "L") & (ee.graph.str.startswith("er")) & (ee.sig == 0.25) & (ee.des != "bern")]
put("erSdRatioLo", ee.sd_ratio_to_bern.min(), "{:.1f}"); put("erSdRatioHi", ee.sd_ratio_to_bern.max(), "{:.1f}")
put("egoGcrRedLo", 100 * ez[ez.graph == "ego"].rel_reduction.min(), "{:.0f}"); put("egoGcrRedHi", 100 * ez[ez.graph == "ego"].rel_reduction.max(), "{:.0f}")
# the data-based bias estimate b-hat = REG-Q - REG-L under Bernoulli and cluster-level p
bs = T("h9_biasse"); bs = bs[bs.rname.isin(["conc", "conv", "thresh"]) & (bs.tier == "declared") & bs.des.isin(["bern", "cbern"]) & (bs.bias_true.abs() > 0.1)].copy()
bs["r"] = bs.bhat_mean / bs.bias_true
put("bhatCells", len(bs), "{}"); put("bhatMedRatio", bs.r.median(), "{:.2f}"); put("bhatShareLow", 100 * (bs.r.abs() < 0.1).mean(), "{:.0f}")
put("bhatMaxRatio", bs.r.max(), "{:.2f}")
# named sign changes
ps = T("pstar")
for _, r in ps.iterrows():
    nm = {"exp-3.0": "Exp", "pow0.5": "Sqrt", "pow3.0": "Cub", "thresh0.0": "Thr"}[r.rname]
    put(f"pstar{nm}Meas", r.roots_measured.replace(";", ", "), "{}"); put(f"pstar{nm}Pred", r.roots_predicted.replace(";", ", "), "{}")
put("pstarMaxDev", max(abs(float(a) - float(b)) for _, r in ps.iterrows() for a, b in zip(r.roots_measured.split(";"), r.roots_predicted.split(";"))), "{:.3f}")
# s.e. ratios of the cover grid (Bernoulli, REG-L) by size
vs = T("variance_se_summary")
vb = vs[(vs.suite == "cover") & (vs.est == "L") & (vs.design == "bern")]
put("seCoverLo", vb.ratio_rms_hc_med.min(), "{:.2f}"); put("seCoverHi", vb.ratio_rms_hc_med.max(), "{:.2f}")
vc = vs[(vs.suite == "h9x") & (vs.est == "L") & (vs.design == "cbern")]
put("seClusterHcLo", vc.ratio_rms_hc_med.min(), "{:.2f}"); put("seClusterHcHi", vc.ratio_rms_hc_med.max(), "{:.2f}")
open(out, "w").write("% generated by paper_numbers.py from results/tables; do not edit\n" +
                     "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in M.items()))
for k, v in M.items():
    print(k, v)
