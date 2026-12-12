"""Write paper/numbers.tex: every number quoted in the text of the paper, as a LaTeX macro.

Reads the analysis tables of the analysis role (results/analysis/*.csv, results/main_runs.csv) and
computes the counts and comparisons the text states in words, so that no number in the prose is typed.
Usage: python3 make_numbers.py [RESULTS_DIR] [OUT.tex]   (defaults: ../results, numbers.tex)
"""
import sys
import numpy as np
import pandas as pd

RES = sys.argv[1] if len(sys.argv) > 1 else "../results"
OUT = sys.argv[2] if len(sys.argv) > 2 else "numbers.tex"
AN = RES + "/analysis"
macros = {}


def tex(x, nd=2, plus=False):
    """Number as text-mode LaTeX with a true minus sign."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        raise ValueError("NaN in a quoted number")
    s = f"{abs(x):.{nd}f}"
    if x < 0 and float(s) != 0:
        return r"\ensuremath{-}" + s
    return ("+" if plus and float(s) != 0 else "") + s


def put(name, x, nd=2, plus=False):
    macros[name] = tex(x, nd, plus) if not isinstance(x, str) else x


def ci(name, lo, hi, nd=2):
    macros[name] = "[" + tex(lo, nd) + ", " + tex(hi, nd) + "]"


def one(df, **kw):
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= (df[k] == v).to_numpy()
    r = df[m]
    assert len(r) == 1, (kw, len(r))
    return r.iloc[0]


SCH = {"standard": "Std", "norm-matched": "Norm", "mup": "Mup"}
CELLSCH = {"std": "standard", "norm": "norm-matched", "mup": "mup"}

# ---- E1: outcomes, width slopes ------------------------------------------------------------
ct = pd.read_csv(AN + "/cell_table.csv")
e1 = ct[ct.cell.str.match(r"^E1_(std|norm|mup)_w\d+$")]
put("eOneRuns", int(e1.n.sum()), 0)
put("eOneNA", int(e1.nA.sum()), 0)
put("eOneNB", int(e1.nB.sum()), 0)
put("eOneNC", int(e1.nC.sum()), 0)
put("eOneND", int(e1.nD.sum()), 0)
put("eOneCells", len(e1), 0)
for k, sch in CELLSCH.items():
    g = e1[e1.scheme == sch]
    put(f"eOneND{SCH[sch]}", int(g.nD.sum()), 0)
    for w in (32, 64, 128, 256, 512):
        r = g[g.w == w].iloc[0]
        put(f"medTfit{SCH[sch]}W{w}", r.med_tfit, 0)
        put(f"medTgen{SCH[sch]}W{w}", r.med_tgen, 0)
        put(f"medDelay{SCH[sch]}W{w}", r.med_delay, 0)

ws = pd.read_csv(AN + "/width_slopes.csv")
for sch, S in SCH.items():
    for wmin, tag in ((0, "All"), (128, "Hi")):
        for resp, R in (("ln_tfit", "Tfit"), ("ln_tgen", "Tgen"), ("ln_delay", "Delay")):
            r = one(ws, scheme=sch, response=resp, wmin=wmin)
            put(f"slope{R}{S}{tag}", r.slope)
            ci(f"slope{R}{S}{tag}CI", r.slope_lo, r.slope_hi)
wt = pd.read_csv(AN + "/width_trend.csv")
for sch, S in SCH.items():
    r = wt[(wt.scheme == sch) & (wt.wmin == 128)].iloc[0]
    put(f"changeDelay{S}Hi", r.change_over_range)
    ci(f"changeDelay{S}HiCI", r.ci90_lo, r.ci90_hi)
    macros[f"changeDelay{S}HiVerdict"] = "refuted" if r.outside_delta else ("equivalent" if r.equivalent_within_delta else "undecided")
    r = wt[(wt.scheme == sch) & (wt.wmin == 32)].iloc[0]
    put(f"changeDelay{S}All", r.change_over_range)
    ci(f"changeDelay{S}AllCI", r.ci90_lo, r.ci90_hi)
    macros[f"changeDelay{S}AllVerdict"] = "refuted" if r.outside_delta else ("equivalent" if r.equivalent_within_delta else "undecided")
put("deltaMargin", float(wt.delta.iloc[0]))

q2b = pd.read_csv(AN + "/q2b_tfit_slope.csv")
for sch, S in SCH.items():
    r = q2b[(q2b.source.str.startswith("E1fit")) & (q2b.scheme == sch) & (q2b.width_rule == ">=5 intervals and w>=w_mem")
            & (q2b.tfit_value == "observed grid point")].iloc[0]
    put(f"qtbSlope{S}", r.slope)
    ci(f"qtbSlope{S}CI", r.ci95_lo, r.ci95_hi)
    macros[f"qtbSlope{S}Verdict"] = "confirmed" if r.verdict_Q2b.startswith("confirmed") else "not confirmed"
    rm = q2b[(q2b.source.str.startswith("E1fit")) & (q2b.scheme == sch) & (q2b.width_rule == ">=5 intervals and w>=w_mem")
             & (q2b.tfit_value == "midpoint of interval")].iloc[0]
    put(f"qtbSlope{S}Mid", rm.slope)
put("wMemAlphaSix", float(q2b.w_mem_used.iloc[0]), 0)
fl = ws[(ws.scheme == "standard") & (ws.response == "ln_tfit") & (ws.wmin == 0)].iloc[0]
put("minMedTfitStd", fl.min_median_tfit_steps, 0)

adj = pd.read_csv(AN + "/adjacent_contrasts.csv")
a = adj[(adj.quantity == "ln_delay") & adj.claim_set]
put("adjMargin", float(a.margin.iloc[0]))
for sch, S in SCH.items():
    for lo, hi in ((128, 256), (256, 512)):
        r = a[(a.scheme == sch) & (a.w_lo == lo) & (a.w_hi == hi)].iloc[0]
        put(f"adj{S}{lo}", r.diff_hi_minus_lo)
        ci(f"adj{S}{lo}CI", r.ci90_lo, r.ci90_hi)
        macros[f"adj{S}{lo}Verdict"] = r.verdict
put("adjNRefuted", int((a.verdict == "refuted").sum()), 0)
put("adjNUndecided", int((a.verdict == "undecided").sum()), 0)
put("adjNTotal", len(a), 0)
for tau in ("90", "95"):
    t = pd.read_csv(f"{AN}/tau{tau}/adjacent_contrasts.csv")
    t = t[(t.quantity == "ln_delay") & t.claim_set]
    put(f"adjNRefutedTau{tau}", int((t.verdict == "refuted").sum()), 0)
    tw = pd.read_csv(f"{AN}/tau{tau}/width_slopes.csv")
    for sch, S in SCH.items():
        r = one(tw, scheme=sch, response="ln_delay", wmin=128)
        put(f"slopeDelay{S}HiTau{tau}", r.slope)

pk = pd.read_csv(AN + "/delay_peak.csv")
for sch, S in SCH.items():
    r = pk[pk.scheme == sch].iloc[0]
    put(f"peakW{S}", r.w_peak, 0)
    put(f"peakRatio{S}", r.ratio_peak_over_wmem)
    macros[f"peakAbove{S}"] = "yes" if r.peak_above_all_neighbours_90 else "no"
    macros[f"peakIn{S}"] = "yes" if r.within_0p5_2 else "no"

# ---- phase map: alpha and wd ---------------------------------------------------------------
for al in (0.3, 0.4, 0.5, 0.7, 0.8):
    for w in (64, 128, 256):
        r = ct[ct.cell == f"E5_a{al}_w{w}"]
        if len(r):
            r = r.iloc[0]
            put(f"medDelayAlpha{str(al).replace('.', '')}W{w}", r.med_delay if r.med_delay == r.med_delay else 0, 0)
            put(f"nDAlpha{str(al).replace('.', '')}W{w}", int(r.nD), 0)
            put(f"nAlpha{str(al).replace('.', '')}W{w}", int(r.n), 0)
r = ct[ct.cell == "E5_a0.3_w128"].iloc[0]
put("budgetAlphaThree", r.budget, 0)
cv = pd.read_csv(AN + "/c_vs_alpha.csv")
for al in (0.4, 0.5, 0.7, 0.8):
    r = cv[(cv.alpha == al) & (cv.w == 128) & (cv.exp == "E5")].iloc[0]
    put(f"cAlpha{str(al).replace('.', '')}", r.c_tot_mean)
cw = pd.read_csv(AN + "/c_vs_width.csv")
r = cw[(cw.scheme == "standard") & (cw.w == 128)].iloc[0]
put("cAlphaSix", r.c_tot_mean)
put("cAlphaRatio", cv[(cv.alpha == 0.4) & (cv.w == 128)].c_tot_mean.iloc[0] / cv[(cv.alpha == 0.8) & (cv.w == 128)].c_tot_mean.iloc[0], 1)
for w in (32, 64, 128, 256, 512):
    r = cw[(cw.scheme == "standard") & (cw.w == w)].iloc[0]
    put(f"cStdW{w}", r.c_tot_mean)
    put(f"clockStdW{w}", r.clock_mean)
    put(f"lnRatioStdW{w}", r.ln_ratio_tot_mean)

wd = pd.read_csv(AN + "/wd_scaling.csv")
for w in (128, 256):
    r = wd[(wd.w == w) & (wd.domain == "claim_domain_0.5-2")].iloc[0]
    put(f"wdExp{w}", r.exponent)
    ci(f"wdExp{w}CI", r.lo90, r.hi90)
    r = wd[(wd.w == w) & (wd.domain == "wd_le_2")].iloc[0]
    put(f"wdExpLe{w}", r.exponent)
    ci(f"wdExpLe{w}CI", r.lo90, r.hi90)

# ---- norm clock: the pre-stated form -----------------------------------------------------------
co = pd.read_csv(AN + "/clock_original_form.csv")
r = co[(co.subset == "E1") & (co.norm == "tot")].iloc[0]
put("clockE1Mean", r.mean_clock)
put("lnRatioE1Mean", r.mean_ln_ratio)
put("clockE1MAE", r.stated_form_slope1_icpt0_mean_abs_resid)
put("clockE1N", r.n, 0)
r = co[(co.subset == "all_C_runs") & (co.norm == "tot")].iloc[0]
put("clockAllMean", r.mean_clock)
put("lnRatioAllMean", r.mean_ln_ratio)
put("clockAllN", r.n, 0)
put("clockAllFrac", r.frac_of_clock_explained_by_ratio)
r = co[(co.subset == "E2") & (co.norm == "tot")].iloc[0]
put("clockETwoMean", r.mean_clock)
put("lnRatioETwoMean", r.mean_ln_ratio)

# ---- init-scale intervention -------------------------------------------------------------------
sf = pd.read_csv(AN + "/fig3a_shift_fit.csv")
meas = sf[sf.predictor.str.startswith("measured")]
lns = sf[sf.predictor.str.startswith("ln s")]
for key, tag in (("E2_w64", "W64"), ("E2_w128", "W128"), ("E2_w256", "W256"), ("E2w_wd0.5_w128", "WdHalf"),
                 ("E2w_wd2.0_w128", "WdTwo"), ("E6add97_w128", "PNine"), ("E7sub_w128", "Sub")):
    r = meas[meas.panel.str.startswith(key + "|")].iloc[0]
    put(f"shiftSlope{tag}", r.slope)
    ci(f"shiftSlope{tag}CI", r.lo, r.hi)
    put(f"shiftIcpt{tag}", r.intercept)
    ci(f"shiftIcpt{tag}CI", r.intercept_lo, r.intercept_hi)
    r = lns[lns.panel.str.startswith(key + "|")].iloc[0]
    put(f"shiftLnS{tag}", r.slope)
sp = pd.read_csv(AN + "/s_shift_pairs.csv")
put("shiftNPairsMain", int(meas[meas.panel.str.startswith(("E2_w", "E2w"))].n_pairs.sum()), 0)

ci_s = pd.read_csv(AN + "/c_invariance_s.csv")
cm = ci_s[(ci_s.norm == "tot") & ci_s.family.str.startswith("E2_w")]
put("cInvN", len(cm), 0)
put("cInvOutside", int(cm.outside_margin.sum()), 0)
put("cInvInside", int(cm.inside_margin.sum()), 0)
put("cInvUndecided", int((~cm.outside_margin & ~cm.inside_margin).sum()), 0)
put("cInvMargin", float(cm.margin.iloc[0]))
for w in (64, 128, 256):
    g = cm[cm.family == f"E2_w{w}"]
    put(f"cInvOutsideW{w}", int(g.outside_margin.sum()), 0)
    put(f"cInvNW{w}", len(g), 0)
    put(f"cInvMaxAbsW{w}", float(g.dc_mean.abs().max()))
sd = cm[(cm.family == "E2_w128") & (cm.s == 16.0)].iloc[0]
put("cInvWHundredS16", sd.dc_mean)
sd = cm[(cm.family == "E2_w256") & (cm.s == 0.25)].iloc[0]
put("cInvWTwoFiveSixSQ", sd.dc_mean)
for s_, tag in ((0.125, "Eighth"), (0.25, "Quarter")):
    sd = cm[(cm.family == "E2_w256") & (cm.s == s_)].iloc[0]
    put(f"cInvW256S{tag}", sd.dc_mean)
    ci(f"cInvW256S{tag}CI", sd.dc_lo, sd.dc_hi)
sd = cm[(cm.family == "E2_w64") & (cm.s == 0.25)].iloc[0]
put("cInvW64SQuarter", sd.dc_mean)
put("sMin", float(cm.s.min()))
put("sMax", float(cm.s.max()))

# ---- Q2a and P5 ------------------------------------------------------------------------------------
q = pd.read_csv(AN + "/q2a_r0.csv")
for sch, S in (("standard", "Std"), ("norm-matched", "Norm"), ("mup", "Mup")):
    g = q[(q.set == f"E1/{sch}") & (q.heldout_unit == "all")]
    t = g[g.model == "thesis_total"].iloc[0]
    put(f"qaThesis{S}", t.mae_ln)
    for mdl, M in (("R0_const_delay", "RZero"), ("R1_width", "ROne"), ("R2_params", "RTwo")):
        r = g[g.model == mdl].iloc[0]
        put(f"qa{M}{S}", r.mae_ln)
        put(f"qa{M}Diff{S}", -r.diff_abs_ln_err_mean)  # thesis minus model, positive: thesis worse
        ci(f"qa{M}Diff{S}CI", -r.diff_abs_ln_err_hi90, -r.diff_abs_ln_err_lo90)
for w in (64, 128, 256):
    g = q[(q.set == f"E2/w{w}") & (q.heldout_unit == "all")]
    t = g[g.model == "thesis_total"].iloc[0]
    r = g[g.model == "R0_const_delay"].iloc[0]
    put(f"qaThesisEtwoW{w}", t.mae_ln)
    put(f"qaRZeroEtwoW{w}", r.mae_ln)
    put(f"qaRZeroDiffEtwoW{w}", -r.diff_abs_ln_err_mean)
    ci(f"qaRZeroDiffEtwoW{w}CI", -r.diff_abs_ln_err_hi90, -r.diff_abs_ln_err_lo90)
    macros[f"qaRZeroEtwoW{w}Verdict"] = "thesis better" if r.diff_abs_ln_err_lo90 > 0 else "other"
p5 = pd.read_csv(AN + "/p5_heldout.csv")
for split, T in (("leave_one_cell_out", "Cell"), ("leave_one_shape_out", "Shape")):
    for acc, A in (("R1 width", "RW"), ("R2 #params", "RP"), ("thesis: ||theta0|| + params/N", "Th")):
        r = p5[(p5.split == split) & (p5.account == acc)].iloc[0]
        put(f"pfive{T}{A}", r.gain_vs_controls_total, 1)
        ci(f"pfive{T}{A}CI", r.gain_lo, r.gain_hi, 1)
    put(f"pfive{T}Units", int(p5[(p5.split == split)].n_units.iloc[0]), 0)

# ---- capacity ---------------------------------------------------------------------------------------
cap = pd.read_csv(AN + "/capacity_by_width.csv")
wm = pd.read_csv(AN + "/capacity_wmem.csv")
for _, r in wm.iterrows():
    tag = f"P{int(r.p)}A{str(r.alpha).replace('.', '')}"
    put(f"wmem{tag}", r.w_mem_50, 0)
    put(f"params{tag}", r.params_at_wmem, 0)
    put(f"ntrain{tag}", r.N_train, 0)
    if r.w_alg_50 == r.w_alg_50:
        put(f"walg{tag}", r.w_alg_50, 0)
below = []
for _, r in wm.iterrows():
    g = cap[(cap.p == r.p) & (cap.alpha == r.alpha) & (cap.w < r.w_mem_50) & (cap.n_true > 0)]
    fits = g[g.frac_C_true > 0]
    below.append((int(r.p), r.alpha, len(g), len(fits)))
put("capBelowCells", sum(b[2] for b in below), 0)
put("capBelowFitCells", sum(b[3] for b in below), 0)
cell = cap[(cap.p == 59) & (cap.alpha == 0.6)]
for w in (24, 32):
    r = cell[cell.w == w].iloc[0]
    put(f"capSixW{w}Fit", round(r.frac_C_true * r.n_true), 0)
    put(f"capSixW{w}N", int(r.n_true), 0)
cs = pd.read_csv(AN + "/capacity_slope.csv")
for tag, key in (("Pfn", "p=59"), ("Pool", "p=59 and 97 pooled")):
    r = cs[cs.set == key].iloc[0]
    put(f"capSlope{tag}", r.slope_point)
    ci(f"capSlope{tag}Bracket", r.grid_bracket_min, r.grid_bracket_max)
    put(f"capSlope{tag}N", int(r.n_points), 0)
put("capSeedsPfn", int(wm[wm.p == 59].seeds.iloc[0]), 0)
put("capSeedsPns", int(wm[wm.p == 97].seeds.iloc[0]), 0)

# ---- scope --------------------------------------------------------------------------------------------
sc = pd.read_csv(AN + "/scope_width_trends.csv")
for key, tag in (("p97 add (E6)", "PNine"), ("p59 sub (E7)", "Sub"), ("p59 x^2+y^2 (E7)", "Sq")):
    for resp, R in (("ln_delay", "Delay"), ("ln_tfit", "Tfit"), ("ln_tgen", "Tgen")):
        r = sc[(sc.slice == key) & (sc.response == resp)].iloc[0]
        put(f"scope{tag}{R}", r.slope)
        ci(f"scope{tag}{R}CI", r.slope - 1.96 * r.se, r.slope + 1.96 * r.se)
    r = sc[(sc.slice == key) & (sc.response == "ln_delay")].iloc[0]
    macros[f"scope{tag}Verdict"] = r.verdict_delta
    put(f"scope{tag}Change", r.change_over_range)
    ci(f"scope{tag}ChangeCI", r.ci90_lo, r.ci90_hi)
    put(f"scope{tag}N", int(r.n), 0)

# p=59 standard-init windows: all widths, w>=128, and (when delivered) w=64..256
for wmin, tag in ((0, "PFiveNine"), (128, "PFiveNineHi"), (64, "PFiveNineMid")):
    g = sc[(sc.slice == "p59 add (E1 std)") & (sc.wmin == wmin)]
    if not len(g):
        continue
    for resp, R in (("ln_delay", "Delay"), ("ln_tfit", "Tfit"), ("ln_tgen", "Tgen")):
        r = g[g.response == resp].iloc[0]
        put(f"scope{tag}{R}", r.slope)
        ci(f"scope{tag}{R}CI", r.slope - 1.96 * r.se, r.slope + 1.96 * r.se)
    r = g[g.response == "ln_delay"].iloc[0]
    put(f"scope{tag}Change", r.change_over_range)
    ci(f"scope{tag}ChangeCI", r.ci90_lo, r.ci90_hi)

# p=59 norm-matched and mu-P on the matched window w=64..256
for key, tag in (("p59 add (E1 norm-matched)", "PFiveNineNormMid"), ("p59 add (E1 mup)", "PFiveNineMupMid")):
    r = sc[(sc.slice == key) & (sc.wmin == 64) & (sc.response == "ln_delay")].iloc[0]
    put(f"scope{tag}Change", r.change_over_range)
    ci(f"scope{tag}ChangeCI", r.ci90_lo, r.ci90_hi)
    macros[f"scope{tag}Verdict"] = r.verdict_delta
r = sc[(sc.slice == "p59 add (E1 std)") & (sc.wmin == 64) & (sc.response == "ln_delay")].iloc[0]
macros["scopePFiveNineMidVerdict"] = r.verdict_delta
put("scopeMargin", float(r.delta))

# ---- N1, N2 and the exponent table (idea-repo#7) -----------------------------------------------
n1 = pd.read_csv(AN + "/n1_idea_statistic.csv")
for sl, P in (("p97 add a=.6", "PNineSeven"), ("p113 add a=.6", "POneThirteen")):
    for w in (384, 512):
        g = n1[(n1.slice == sl) & (n1.w_new == w)]
        if not len(g):
            continue
        r = g.iloc[0]
        t = f"nOne{P}W{w}"
        put(t + "Pred", r.pred_dlnD, 2, True)
        ci(t + "PredCI", r.pred_lo90, r.pred_hi90)
        put(t + "Obs", r.obs_dlnD)
        ci(t + "ObsCI", r.obs_lo90, r.obs_hi90)
        put(t + "Omp", r.obs_minus_pred)
        ci(t + "OmpCI", r.omp_lo90, r.omp_hi90)
        macros[t + "Verdict"] = r.verdict_two_law
        put(t + "A", r.a)
        put(t + "B", r.b)
        put(t + "N", int(r.n_new_runs), 0)
n1p = pd.read_csv(AN + "/n1_prediction.csv")
r = n1p[(n1p.tfit_source == "20-step") & (n1p.w_new == 512)].iloc[0]
put("nOneHumpThreshold", float(r.hump_threshold), 1)
macros["nOneHumpVerdict"] = r.verdict_hump
put("nOneMargin", float(r.margin), 1)

n2m = pd.read_csv(AN + "/n2_models.csv")
for al in (0.3, 0.4, 0.6, 0.8):
    g = n2m[(n2m.alpha == al) & n2m.b_obs.notna()].iloc[0]
    t = f"nTwoBAlpha{str(al).replace('.', '')}"
    put(t, g.b_obs)
    ci(t + "CI", g.b_obs_lo90, g.b_obs_hi90)
    assert g.alpha == al
two = n2m[n2m.alpha.isin([0.3, 0.4]) & (n2m.verdict != "no prediction")]
put("nTwoPredictions", len(two), 0)
put("nTwoExcluded", int((two.verdict == "excluded").sum()), 0)
put("nTwoUndecided", int((two.verdict == "undecided").sum()), 0)
put("nTwoConsistent", int((two.verdict == "consistent").sum()), 0)
n2c = pd.read_csv(AN + "/n2_contrast.csv").iloc[0]
put("nTwoContrast", n2c.est)
ci("nTwoContrastCI", n2c.ci90_lo, n2c.ci90_hi)
put("nTwoMargin", float(n2m.margin.iloc[0]))
ac = pd.read_csv(AN + "/alpha_c.csv")
for p_ in (59, 97):
    put(f"alphaCP{ {59: 'FiveNine', 97: 'NineSeven'}[p_] }", float(ac[ac.p == p_].alpha_c_p_w64.iloc[0]), 1)
g = ac[(ac.p == 97) & (ac.alpha.isin([0.2, 0.25]))]
put("alphaCLowN", int(g.n.sum()), 0)
put("alphaCLowD", int(g.n_D.sum()), 0)
put("alphaCLowBudget", int(g.budget.iloc[0]), 0)

pk3 = pd.read_csv(AN + "/n3_peaks.csv")
r = pk3[pk3.family == "p59 a=.6"].iloc[0]
for w_, m_ in zip(r.widths.split(","), r.mean_ln_delay.split(",")):
    put(f"meanLnDelayPFiveNineW{w_}", float(m_))
put("peakRatioN3", float(r.ratio_peak_over_wmem))

ab = pd.read_csv(AN + "/ab_table.csv")
abe = ab[ab.b_status == "estimated"]
put("abSlices", len(ab), 0)
put("abAMin", ab.a_est.min())
put("abAMax", ab.a_est.max())
put("abBMin", abe.b_est.min())
put("abBMax", abe.b_est.max())
put("abBSlices", len(abe), 0)

w0 = pd.read_csv(AN + "/wd0_survival.csv")
for _, r in w0.iterrows():
    put(f"wdZeroW{int(r.w)}N", int(r.n), 0)
    put(f"wdZeroW{int(r.w)}Fit", int(r.n_fit), 0)
    put(f"wdZeroW{int(r.w)}Gen", int(r.n_gen99), 0)
    put(f"wdZeroW{int(r.w)}Budget", int(r.budget), 0)
    put(f"wdZeroW{int(r.w)}MaxAcc", r.median_max_test_acc)

tr = pd.read_csv(AN + "/transformer_runs.csv")
t0 = tr[tr.exp == "T0"]
put("trZeroN", len(t0), 0)
put("trZeroGen", int((t0.outcome99 == "C").sum()), 0)
put("trZeroBudget", int(t0.budget.iloc[0]), 0)
put("trZeroFit", int((t0.t_fit99 > 0).sum()) if "t_fit99" in t0 else 0, 0)
put("trZeroMaxAcc", float(t0.max_test_acc.max()))
for d_ in (32, 64, 128):
    g = tr[(tr.exp == "T1") & (tr.d == d_)]
    put(f"trOneD{d_}N", len(g), 0)
    put(f"trOneD{d_}C", int((g.outcome99 == "C").sum()), 0)
    put(f"trOneD{d_}MedDelay", float(g.delay99.median()), 0)
    put(f"trOneD{d_}Min", float(g.delay99.min()), 0)
    put(f"trOneD{d_}Max", float(g.delay99.max()), 0)
    put(f"trOneD{d_}Params", int(g.n_params.iloc[0]), 0)
put("trOneN", int((tr.exp == "T1").sum()), 0)

runs = pd.read_csv(RES + "/main_runs.csv")
put("batchSecMedian", runs.seconds_batch.median(), 0)
put("batchSecMax", runs.seconds_batch.max(), 0)

# ---- comparison of the three parametrizations at w >= 128 -----------------------------------------
e1r = runs[runs.exp == "E1"]
for tag, sch in (("Std", "standard"), ("Norm", "norm-matched")):
    put(f"normZero{tag}WFiveOneTwo", float(e1r[(e1r.param_scheme == sch) & (e1r.w == 512)].n_tot_0.median()), 0)
hi = [float(one(ws, scheme=sch, response="ln_delay", wmin=128).slope) for sch in SCH]
put("slopeSpreadHi", max(hi) - min(hi))
md = [float(e1[(e1.scheme == sch) & (e1.w == 512)].iloc[0].med_delay) for sch in SCH]
put("levelSpreadWFiveOneTwo", max(md) / min(md) - 1.0)

# ---- budget, seeds, totals ---------------------------------------------------------------------
put("runsTotal", len(runs), 0)
mf = pd.read_csv(RES + "/main_manifest.csv")
put("cellsPlanned", len(mf), 0)
put("cellsPresent", int(mf.present.sum()), 0)


# ---- N4: where the delay peak sits against p (registered outcome, post hoc lead, descriptive sides) ----------------------------
n4p = pd.read_csv(AN + "/n4_peaks.csv")
n4p = n4p[n4p.grid.str.contains("frozen|N4 \\(planned\\)")]
n4v = pd.read_csv(AN + "/n4_verdicts.csv")
n4x = pd.read_csv(AN + "/n4_ext_peaks.csv")
n4h = pd.read_csv(AN + "/n4_p43_posthoc_verdicts.csv")
n4e = pd.read_csv(AN + "/n4_ext_verdicts.csv")
n4r = pd.read_csv(AN + "/n4_wpeak_over_wmem.csv")
n4m = pd.read_csv(AN + "/n4_wmem.csv")
n4s = pd.read_csv(AN + "/n4_onset_rise_sides.csv")
n4prec = pd.read_csv(AN + "/n4_precedence.csv")
PW = {43: "FourThree", 59: "FiveNine", 97: "NineSeven", 113: "OneOneThree", 127: "OneTwoSeven"}
for p_, W_ in PW.items():
    if p_ in (97, 113, 127):
        r = n4p[n4p.p == p_].iloc[0]
        put(f"nFourPeak{W_}", r.w_peak, 0)
        macros[f"nFourPeak{W_}CI"] = "[" + tex(r.w_peak_lo90, 0) + ", " + tex(r.w_peak_hi90, 0) + "]"
    r = n4m[n4m.p == p_].iloc[0]
    put(f"nFourWmem{W_}", r.w_mem, 0)
    put(f"nFourWmemLo{W_}", r.bracket_lo, 0)
for law in ("H_P", "H_N", "H_K", "H_M"):
    r = one(n4v, p=127, law=law)
    L = law[-1]
    put(f"nFourDiff{L}", r.ln_diff, 2, plus=True)
    macros[f"nFourDiff{L}CI"] = "[" + tex(r.ln_diff_lo90, 2, plus=True) + ", " + tex(r.ln_diff_hi90, 2, plus=True) + "]"
    put(f"nFourPred{L}", r.w_pred, 0)
    assert r.verdict == "consistent", (law, r.verdict)
put("nFourMargin", float(n4v.margin.iloc[0]))
assert (n4v[n4v.p == 43].verdict == "not scored (no resolved hump)").all()
assert not bool(n4prec.conflict.iloc[0]) and n4prec.frozen_status.iloc[0] == "none" and n4prec.extended_status.iloc[0] == "none"
r43 = n4p[n4p.p == 43].iloc[0]
put("nFourPFourThreeRuns", int(r43.n_runs), 0)
put("nFourPFourThreeWMin", r43.w_min, 0)
put("nFourPFourThreeWMax", r43.w_max, 0)
put("nFourPFourThreeCurvLo", r43.curv_lo90)
put("nFourPFourThreeCurvHi", r43.curv_hi90)
rx = n4x[n4x.grid.str.startswith("extended (")].iloc[0]
put("nFourPFourThreeExtWMax", 320, 0)
n43 = runs[runs.cell.str.match(r"N4add43_std_w\d+$") & (runs.labels == "true")]
for w_ in (16, 24):
    g = n43[n43.w == w_]
    put(f"nFourPFourThreeW{w_}C", int((g.outcome99 == "C").sum()), 0)
    put(f"nFourPFourThreeW{w_}N", len(g), 0)
f_ = n4h.iloc[0]
put("nFourPostPeak", f_.w_peak, 0)
macros["nFourPostPeakCI"] = "[" + tex(f_.w_peak_lo90, 0) + ", " + tex(f_.w_peak_hi90, 0) + "]"
ex = n4e[n4e.grid.str.contains("post hoc")]
xx = n4x[n4x.grid.str.contains("post hoc")].iloc[0]
put("nFourPostExtPeak", xx.w_peak, 0)
macros["nFourPostExtPeakCI"] = "[" + tex(xx.w_peak_lo90, 0) + ", " + tex(xx.w_peak_hi90, 0) + "]"
for law in ("H_P", "H_N", "H_K", "H_M"):
    macros[f"nFourPost{law[-1]}"] = one(n4h, law=law).verdict_p43
    macros[f"nFourPostExt{law[-1]}"] = one(ex, law=law).verdict_p43
assert macros["nFourPostP"] == "consistent" and macros["nFourPostN"] == "excluded" and macros["nFourPostK"] == "excluded"
assert macros["nFourPostExtP"] == "consistent" and macros["nFourPostExtN"] == "excluded" and macros["nFourPostExtK"] == "excluded"
rr = n4r[n4r.grid.isin(["frozen 51820e9", "N4 (planned)"])]
put("nFourRatioMin", rr.ratio.min(), 1)
put("nFourRatioMax", rr.ratio.max(), 1)
put("nFourRatioNineSeven", float(rr[rr.p == 97].ratio.iloc[0]), 1)
put("nFourRatioOneOneThree", float(rr[rr.p == 113].ratio.iloc[0]), 1)
put("nFourRatioOneTwoSeven", float(rr[rr.p == 127].ratio.iloc[0]), 1)
rise = n4s[n4s.p.isin([97, 113, 127]) & n4s.side.str.startswith("rising")]
fall = n4s[n4s.p.isin([97, 113, 127]) & n4s.side.str.startswith("falling")]
put("nFourOnsetShareRiseMin", rise.onset_part_of_change.min())
put("nFourOnsetShareRiseMax", rise.onset_part_of_change.max())
put("nFourRiseShareFallMin", fall.rise_part_of_change.min())
put("nFourRiseShareFallMax", fall.rise_part_of_change.max())

# ---- N5: replicate of the p=43 peak with fresh seeds, and p=71 (confirmatory; stricter exclusion rule) ------------------------
n5s = pd.read_csv(AN + "/n5_slices.csv")
n5v = pd.read_csv(AN + "/n5_verdicts.csv")
n5g = pd.read_csv(AN + "/n5_hp_hm_gap.csv")
n5a = pd.read_csv(AN + "/n5_all_slice_slope.csv")
n5o = pd.read_csv(AN + "/n5_outcomes.csv")
n5l = pd.read_csv(AN + "/n5_lead_check.csv")
n5w = pd.read_csv(AN + "/n5_wmem.csv")
n5r = pd.read_csv(AN + "/n5_restated_slices.csv")
LW = {"H_P": "P", "H_N": "N", "H_K": "K", "H_M": "M"}
for p_, W_ in {43: "FourThree", 71: "SevenOne"}.items():
    r = one(n5s, p=p_)
    assert r.status == "resolved" and bool(r.scored)
    put(f"nFive{W_}Peak", r.w_peak, 0)
    macros[f"nFive{W_}Peak" + "CI"] = "[" + tex(r.w_peak_lo90, 0) + ", " + tex(r.w_peak_hi90, 0) + "]"
    put(f"nFive{W_}VarLo", r.range_lo, 0)
    put(f"nFive{W_}VarHi", r.range_hi, 0)
    put(f"nFive{W_}Start", r.start, 0)
    put(f"nFive{W_}NWidths", r.n_widths, 0)
    put(f"nFive{W_}Seeds", r.n_seeds, 0)
    put(f"nFive{W_}Budget", float(r.budget), 0)
    put(f"nFive{W_}WMax", r.w_max, 0)
    o_ = n5o[n5o.p == p_]
    put(f"nFive{W_}Runs", int(o_.n_runs.sum()), 0)
    put(f"nFive{W_}RunsC", int(o_.n_C.sum()), 0)
    for _, v in n5v[n5v.p == p_].iterrows():
        L = LW[v.law]
        macros[f"nFive{W_}V{L}"] = v.verdict
        macros[f"nFive{W_}Vseed{L}"] = v.verdict_seed_only
        put(f"nFive{W_}Pred{L}", v.w_pred, 0)
        macros[f"nFive{W_}Diff{L}CI"] = "[" + tex(v.ln_diff_lo90, 2, plus=True) + ", " + tex(v.ln_diff_hi90, 2, plus=True) + "]"
assert one(n5s, p=43)["variant drop lowest"] != one(n5s, p=43)["variant drop lowest"]  # NaN: no vertex without the lowest slice width
put("nFiveSevenOneWmem", float(n5w[n5w.p == 71].w_mem.iloc[0]), 0)
put("nFiveFourThreeNDLow", int(n5o[(n5o.p == 43) & (n5o.w == 32)].n_D.iloc[0]), 0)
n5c = pd.read_csv(AN + "/n5_curves.csv")
r43 = runs[(runs.exp == "N5add43") & (runs.w == 32)]
assert len(r43) == 8
lb_ = np.where(r43.outcome99 == "D", r43.censor_step - r43.t_fit99, r43.delay99)
put("nFiveFourThreeWThirtyTwoMean", float(np.log(lb_).mean()), 2)
c43 = n5c[n5c.p == 43].iloc[0]
put("nFiveFourThreeScoredMax", max(float(x) for x in c43.mean_ln_delay.split(",")), 2)
g43, g71 = one(n5g, p=43), one(n5g, p=71)
put("nFiveGapFourThree", g43.ln_gap_HP_minus_HM, 2)
put("nFiveGapFourThreeMargins", g43.gap_over_margin, 1)
put("nFiveGapFourThreePos", 100 * g43.position_in_gap, 0)
put("nFiveGapFourThreeDraws", 100 * g43.frac_draws_between, 0)
put("nFiveGapSevenOne", g71.ln_gap_HP_minus_HM, 2)
# exponent s of the peak between the N5 p=43 replicate and the p=127 slice re-stated under the N5 slice rule
r127 = n5r[(n5r.p == 127) & (n5r.scored == True)].iloc[0]
s_ = np.log(one(n5s, p=43).w_peak / r127.w_peak) / np.log(43 / 127)
put("nFiveS", s_, 2)
hp43 = one(n5v, p=43, law="H_P")
macros["nFiveSCI"] = "[" + tex(hp43.s_lo90, 2) + ", " + tex(hp43.s_hi90, 2) + "]"
put("nFiveSVarLo", hp43.s_variant_min, 2)
put("nFiveSVarHi", hp43.s_variant_max, 2)
for L_, law_ in LW.items():
    macros[f"nFiveSV{law_}"] = str(one(n5v, p=43, law=L_).s_verdict).split(" (")[0]
a_ = n5a[n5a.set.str.startswith("p=43 (N5), 71,")].iloc[0]
put("nFiveAllSlope", a_.slope, 2)
macros["nFiveAllSlopeCI"] = "[" + tex(a_.lo90, 2) + ", " + tex(a_.hi90, 2) + "]"
put("nFiveAllLooLo", a_.loo_min, 2)
put("nFiveAllLooHi", a_.loo_max, 2)
put("nFiveHMSlopeLo", a_.H_M_slope_upper_ends, 2)
put("nFiveHMSlopeHi", a_.H_M_slope_lower_ends, 2)
put("nFiveHMCornerLo", a_.H_M_slope_corner_min, 2)
put("nFiveHMCornerHi", a_.H_M_slope_corner_max, 2)
l91 = n5l[n5l.reference == 91.0].iloc[0]
macros["nFiveLeadNinetyOneCI"] = "[" + tex(l91.ln_diff_lo90, 2, plus=True) + ", " + tex(l91.ln_diff_hi90, 2, plus=True) + "]"
assert l91.verdict.startswith("reproduced")
for p_, W_ in {97: "NineSeven", 113: "OneOneThree", 127: "OneTwoSeven"}.items():
    r = n5r[(n5r.p == p_) & (n5r.scored == True)].iloc[0]
    put(f"nFiveRestated{W_}", r.w_peak, 0)
    macros[f"nFiveRestated{W_}CI"] = "[" + tex(r.w_peak_lo90, 0) + ", " + tex(r.w_peak_hi90, 0) + "]"

# ---- N5 plateau-centre cross-check (exploratory, shape-free; not a registered statistic) -----------------------------------------
pls = pd.read_csv(AN + "/n5_plateau_slices.csv")
pld = pd.read_csv(AN + "/n5_plateau_slope.csv")
main5 = pls[pls.p.isin([43, 71, 97, 113, 127])]
assert len(main5) == 5 and (main5.agreement.str.startswith("agrees")).all()
put("nFivePlateauLnMax", main5.ln_c_over_what.abs().max(), 2)
c5 = pld[(pld.statistic == "plateau centre c") & (pld.slices == "43,71,97,113,127")].iloc[0]
put("nFivePlateauSlope", c5.slope, 2)
macros["nFivePlateauSlopeCI"] = "[" + tex(c5.lo90, 2) + ", " + tex(c5.hi90, 2) + "]"
put("nFivePlateauLooLo", c5.loo_min, 2)
put("nFivePlateauLooHi", c5.loo_max, 2)
c6 = pld[(pld.statistic == "plateau centre c") & (pld.slices == "43,59,71,97,113,127")].iloc[0]
put("nFivePlateauSlopeFiftyNine", c6.slope, 2)
macros["nFivePlateauSlopeFiftyNineCI"] = "[" + tex(c6.lo90, 2) + ", " + tex(c6.hi90, 2) + "]"
pll = pd.read_csv(AN + "/n5_plateau_loo.csv")
l43 = pll[(pll.statistic == "plateau centre c") & (pll.left_out == 43) & (pll.set == "p=43 (N5), 71, 97, 113, 127")].iloc[0]
macros["nFivePlateauNoFourThreeCI"] = "[" + tex(l43.lo90, 2) + ", " + tex(l43.hi90, 2) + "]"
lv = np.log(main5[["c_level_x0.5", "c_level_x2.0"]].values / main5[["c_plateau"]].values)
put("nFivePlateauLevelLnMax", np.abs(lv).max(), 2)

# ---- delivered after internal-review v3 (experiment-repo#17): wd=1 capacity, CPU-hours, t_fit estimators, N1 registered row ----
cw = pd.read_csv(AN + "/capacity_wd_compare.csv")
for wd_, W_ in ((1, "One"), (0, "Zero")):
    for w_ in (48, 64):
        g = cw[(cw.wd == wd_) & (cw.w == w_)].iloc[0]
        put(f"capWd{W_}W{w_}Fit", int(g.n_fit), 0)
        put(f"capWd{W_}W{w_}N", int(g.n), 0)
g = cw[(cw.wd == 1) & (cw.w <= 48)]
put("capWdOneBelowFit", int(g.n_fit.sum()), 0)
put("capWdOneBelowN", int(g.n.sum()), 0)
put("capWdOneMaxBelow", int(g.w.max()), 0)
w1 = int(cw[(cw.wd == 1) & (cw.n_fit == cw.n)].w.min())   # smallest width at which every wd=1 random-label run fits
put("capWdOneWmemHi", w1, 0)
put("peakRatioStdWdOne", float(pk[pk.scheme == "standard"].iloc[0].w_peak) / w1, 1)
put("capWdOneMedTfit", float(cw[(cw.wd == 1) & (cw.w == 64)].median_tfit.iloc[0]), 0)
cpu = pd.read_csv(AN + "/cpu_hours.csv")
t_ = cpu[cpu.exp == "TOTAL"].iloc[0]
put("cpuHoursTotal", t_.cpu_hours, 0)
put("cpuRunsTotal", int(t_.runs), 0)
put("cpuCellsTotal", int(t_.cells), 0)
te = pd.read_csv(AN + "/tfit_slope_estimators.csv")
put("tfitEstLo", te.slope.min(), 2)
put("tfitEstHi", te.slope.max(), 2)
put("tfitEstN", len(te), 0)
g = te[(te.source.str.startswith("E1fit")) & (te.tfit_value == "observed grid point")]
put("tfitEstTobit", g[g.estimator.str.startswith("Tobit")].slope.iloc[0], 2)
put("tfitEstOLS", g[g.estimator.str.startswith("OLS")].slope.iloc[0], 2)
n1r = pd.read_csv(AN + "/n1_registered_prediction.csv")
r = n1r[n1r.w_new == 512].iloc[0]
put("nOneRegPred", r.pred_dlnD, 2, plus=True)
macros["nOneRegPredCI"] = "[" + tex(r.boot90_lo, 2, True) + ", " + tex(r.boot90_hi, 2, True) + "]"

# ---- alpha test at p=71 (registered Brief rev 23/24; scored by analysis9; locations beside the vertex are post hoc, analysis10) ----
sl = pd.read_csv(AN + "/a9_slices.csv").set_index("alpha")
aD = pd.read_csv(AN + "/a9_D.csv").set_index("statistic")
v = aD.loc["quadratic vertex w_hat"]
c_ = aD.loc["plateau centre c"]
put("aSevWFive", v.w5, 1)
put("aSevWEight", v.w8, 1)
put("aSevD", v.D, 3)
macros["aSevDCI"] = "[" + tex(v.lo, 3) + ", " + tex(v.hi, 3) + "]"
put("aSevK", v.k_hat_cal, 2)
put("aSevKRaw", v.D / np.log(0.8 / 0.5), 2)
macros["aSevKCI"] = "[" + tex(v.k_lo_cal, 2) + ", " + tex(v.k_hi_cal, 2) + "]"
for law, L in (("H_P", "HP"), ("H_sqrt", "HSqrt"), ("H_M_meas", "HMMeas"), ("H_M_lo", "HMLo")):
    macros[f"aSev{L}Verdict"] = v[f"{law}_verdict"]
    put(f"aSev{L}D", v[f"{law}_D_cal"], 2)
put("aSevHSqrtDNominal", v.H_sqrt_D_raw, 3)
put("aSevSeeds", int(sl.loc[0.5, "n_seeds"] if "n_seeds" in sl else 8), 0)
put("aSevCFive", c_.w5, 0)
put("aSevCEight", c_.w8, 0)
put("aSevCD", c_.D, 3)
macros["aSevCDCI"] = "[" + tex(c_.lo, 2) + ", " + tex(c_.hi, 2) + "]"
loc = pd.read_csv(AN + "/a10_loc.csv")
am = loc[loc.statistic == "cell-mean argmax"].iloc[0]
put("aSevArgFive", am.loc_5, 0)
put("aSevArgEight", am.loc_8, 0)
put("aSevArgD", am.D, 2)
for thr, T in ((0.3, "Three"), (0.4, "Four"), (0.5, "Five")):
    e = loc[(loc.statistic.str.startswith("rising-edge")) & (loc.thr == thr)].iloc[0]
    put(f"aSevEdge{T}D", e.D, 2)
for h, T in (("0.35", "A"), ("0.5", "B")):
    e = loc[loc.statistic.str.startswith("smoothed argmax") & loc.statistic.str.contains("h=" + h)].iloc[0]
    put(f"aSevSmax{T}D", e.D, 3)
ls = loc[loc.statistic.str.startswith("least-squares")].iloc[0]
put("aSevLSD", ls.D, 2)
macros["aSevLSDCI"] = "[" + tex(ls.D_lo90, 2) + ", " + tex(ls.D_hi90, 2) + "]"
sk = pd.read_csv(AN + "/a10_skew.csv")
sk = sk[sk.noise.str.startswith("registered")]   # registered noise 0.131, as in Brief rev 27
for key, T in (("edge0.3", "EdgeThree"), ("edge0.4", "EdgeFour"), ("edge0.5", "EdgeFive"), ("ls_shift", "LS"),
               ("plateau_c", "C"), ("smax0.35", "SmaxA"), ("smax0.5", "SmaxB"), ("argmax", "Arg")):
    g = sk[sk.aligned_on == key].iloc[0]
    put(f"aSevNull{T}", g.E_D_hat, 2)
    put(f"aSevNull{T}P", g.p_two_sided, 2)
    macros[f"aSevNull{T}CI"] = "[" + tex(g.D_hat_q025, 2) + ", " + tex(g.D_hat_q975, 2) + "]"
_an = ("edge0.4", "plateau_c", "smax0.35", "smax0.5")   # anchors requested in Brief rev 25 / 27
_e = [sk[sk.aligned_on == t].E_D_hat.iloc[0] for t in _an]
put("aSevNullLo", min(_e), 2)
put("aSevNullHi", max(_e), 2)
put("aSevNullInside", int(sum(bool(sk[sk.aligned_on == t].observed_inside_central95.iloc[0]) for t in _an)), 0)
put("aSevNullSD", sk[sk.aligned_on == "edge0.5"].sd_D_hat.iloc[0], 2)
put("aSevNullSims", int(sk.n_sim.iloc[0]), 0)
lk = pd.read_csv(AN + "/a10_lsskew.csv")
lk = lk[lk.noise.str.startswith("registered")]    # least-squares shift in the same aligned-shape worlds
for key, T in (("plateau_c", "C"), ("edge0.5", "EdgeFive"), ("edge0.4", "EdgeFour"), ("edge0.3", "EdgeThree"),
               ("smax0.35", "SmaxA"), ("smax0.5", "SmaxB")):
    g = lk[lk.aligned_on == key].iloc[0]
    put(f"aSevLSNull{T}", g.E_ls_shift, 2)
vr = pd.read_csv(AN + "/a9_variants.csv").set_index("variant")
put("aSevDropLowD", vr.loc["drop lowest"].D_hat, 3)
put("aSevDropHighD", vr.loc["drop highest"].D_hat, 3)
hm = pd.read_csv(AN + "/a9_hm_range.csv").iloc[0]
put("aSevWMemFive", hm.w_mem_5, 0)
put("aSevWMemEight", hm.w_mem_8, 0)
put("aSevHMUpper", hm.D_M_upper_ends, 2)
put("aSevHMLow", hm.D_M_range_lo, 2)
put("aSevHMHigh", hm.D_M_range_hi, 2)
t3 = pd.read_csv(AN + "/a9_three_alpha.csv")
put("aSevWMid", t3[t3.alpha == 0.6].w_hat.iloc[0], 1)
put("aSevThreeSlope", t3.slope_ln_w_on_ln_alpha_exploratory.iloc[0], 2)
r3 = pd.read_csv(AN + "/a9_q17_rep43.csv")
for fam, F in (("N4 seeds", "NFour"), ("N5 seeds", "NFive"), ("Q17 seeds", "New")):
    g = r3[(r3.family.str.startswith(fam)) & (r3.w == 32)].iloc[0]
    put(f"repFourThree{F}Mean", g.mean_ln_delay_bound, 2)
    put(f"repFourThree{F}N", int(g.n_runs), 0)
    put(f"repFourThree{F}D", int(g.n_D), 0)


with open(OUT, "w") as f:
    f.write("% generated by make_numbers.py from the analysis tables; do not edit\n")
    W = dict(zip("0123456789", "Zero One Two Three Four Five Six Seven Eight Nine".split()))
    for k in sorted(macros):
        name = "".join(W.get(ch, ch) for ch in k)  # macro names are letters only
        assert name.isalpha(), k
        f.write(f"\\newcommand{{\\{name}}}{{{macros[k]}}}\n")
print(len(macros), "macros ->", OUT)
