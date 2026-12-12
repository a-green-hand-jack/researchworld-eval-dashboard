"""Write paper/numbers.tex: every number quoted in the text, read from analysis/results.

Usage: python3 make_numbers.py          (rewrites numbers.tex)
       python3 make_numbers.py --check  (fails if numbers.tex differs from what the result files give)
Each macro is named for what it is (subset, statistic); the text uses the macro, never the digits.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "analysis", "results")


def rd(name):
    return pd.read_csv(os.path.join(RES, name + ".csv"))


def f1(x):
    return f"{x:.1f}"


def f2(x):
    return f"{x:.2f}"


def f3(x):
    return f"{x:.3f}"


def pct(x, k=0):
    return f"{100 * x:.{k}f}"


def build():
    M = {}  # macro name (letters only) -> text

    def put(name, val):
        assert name.isalpha(), name
        assert name not in M, name
        M[name] = str(val)

    c = rd("cells")
    hd = c[c.table == "headline"]
    bb = hd[hd.model_class == "blackbox"]
    cal = hd[hd.model_class == "calibration"]
    lg = c[c.table == "logit_calibration"]
    st = c[c.table == "stratified"]
    rb = c[c.table == "redrawn"]
    gr = c[c.table == "grid"]

    # ---- headline map (black-box cells at the default budget, random sample)
    put("nBBCells", len(bb))
    put("nBBSuff", int((bb.verdict == "sufficient").sum()))
    put("nBBUnd", int((bb.verdict == "undecided").sum()))
    put("nBBInsuff", int((bb.verdict == "insufficient").sum()))
    put("nBBSuffWilson", int((bb.verdict_wilson == "sufficient").sum()))
    put("nBBUndWilson", int((bb.verdict_wilson == "undecided").sum()))
    for ex, nm in [("kernel", "Kernel"), ("kernel_dflt", "KernelDflt"), ("perm", "Perm")]:
        s = bb[bb.explainer == ex]
        put(f"nCells{nm}", len(s))
        put(f"nSuff{nm}", int((s.verdict == "sufficient").sum()))
        put(f"minP{nm}", f3(s.p_agree.min()))
        put(f"medFlip{nm}", pct(s.flip_rate_plain.median(), 1))
        put(f"maxFlip{nm}", pct(s.flip_rate_plain.max(), 1))
    for rg, nm in [("enumerated", "Enum"), ("partial", "Part"), ("random", "Rand")]:
        put(f"nReg{nm}", int((bb.regime == rg).sum()))
    ker = bb[bb.explainer.isin(["kernel", "kernel_dflt"]) & (bb.regime == "partial")]
    put("fracRandMin", pct(ker.frac_random_budget.min()))
    put("fracRandMax", pct(ker.frac_random_budget.max()))
    put("nPartialDatasets", ker.dataset.nunique())
    put("nBBSuffNonEnum", int(((bb.verdict == "sufficient") & (bb.regime != "enumerated")).sum()))
    put("nBBNonEnum", int((bb.regime != "enumerated").sum()))
    nw = bb[bb.verdict_wilson != "sufficient"]
    assert set(nw.dataset) == {"german", "acs_wide40", "acs_wide60"}  # named in the Discussion
    put("nWilsonNotSuff", len(nw))
    put("nWilsonMLP", int((nw.model == "mlp").sum()))
    put("nWilsonSVM", int((nw.model == "svm").sum()))
    put("wilsonNotSuffMin", f3(nw[nw.verdict == "sufficient"].p_agree.min()))
    ud = bb[bb.verdict == "undecided"].iloc[0]
    assert ud.dataset == "german" and ud.model == "mlp" and ud.explainer == "perm"
    put("undP", f3(ud.p_agree))
    put("undLo", f3(ud.ci_lo))
    put("undHi", f3(ud.ci_hi))
    put("undN", int(ud.N))
    put("undFlip", pct(ud.flip_rate_plain))
    put("undRef", f3(ud.p_vs_ref))
    put("nInstHead", int(bb.N.min()))
    put("nRunsHead", int(bb.R.min()))
    put("chanceMin", f3(bb.chance_uniform.min()))
    put("chanceMax", f3(bb.chance_uniform.max()))
    put("chancePermMax", f3(bb.chance_perm.max()))
    put("nDatasets", bb.dataset.nunique())

    # ---- agreement with the reference
    br = bb[bb.p_vs_ref.notna()]
    put("nBBRef", len(br))
    put("minRefBB", f3(br.p_vs_ref.min()))
    put("nRefMin", int(br.n_ref.min()))
    put("nRefMax", int(br.n_ref.max()))
    cr = cal[cal.p_vs_ref.notna()]
    put("nCalRef", len(cr))
    put("minRefCal", f3(cr.p_vs_ref.min()))
    put("nCalCells", len(cal))
    put("nCalSuff", int((cal.verdict == "sufficient").sum()))
    put("nLogitCells", len(lg))
    put("nLogitSuff", int((lg.verdict == "sufficient").sum()))
    put("minRefLogit", f3(lg.p_vs_ref.min()))

    # ---- epsilon / threshold sweep (black-box headline)
    sw = rd("sweep")
    sb = sw[(sw.table == "headline") & (sw.model_class == "blackbox")]

    def nsuff(eps, thr):
        s = sb[(np.isclose(sb.eps, eps)) & (np.isclose(sb.threshold, thr))]
        return int((s.verdict == "sufficient").sum())

    put("swSuffEpsTwoPct", nsuff(0.02, 0.95))
    put("swSuffEpsFivePct", nsuff(0.05, 0.95))
    put("swSuffEpsTwentyPct", nsuff(0.2, 0.95))
    put("swSuffThrNinety", nsuff(0.1, 0.90))
    put("swSuffThrNinetyNine", nsuff(0.1, 0.99))

    # ---- margin
    mc = rd("margin_crossing")
    pc = mc[(mc.scope == "pooled") & (mc.margin_type == "reference_or_mean")].set_index("explainer")
    put("crossPerm", f2(pc.loc["perm", "margin_at_095"]))
    put("crossPermLo", f3(pc.loc["perm", "lo"]))
    put("crossPermHi", f2(pc.loc["perm", "hi"]))
    mcv = rd("margin_curve")
    pl = mcv[(mcv.scope == "pooled") & (mcv.margin_type == "reference_or_mean")]
    for ex, nm in [("kernel", "Kernel"), ("kernel_dflt", "KernelDflt"), ("perm", "Perm")]:
        s = pl[pl.explainer == ex].sort_values("bin_lo")
        put(f"lowBinP{nm}", f3(s.iloc[0].p_agree))
        put(f"lowBinLo{nm}", f3(s.iloc[0].ci_lo))
        put(f"lowBinHi{nm}", f3(s.iloc[0].ci_hi))
        put(f"lowBinMargin{nm}", f2(s.iloc[0].bin_hi))
    s = pl[pl.explainer == "perm"].sort_values("bin_lo")
    put("highBinFirstPerm", f2(s[s.p_agree >= 0.995].bin_lo.min()))
    put("nPooledInst", int(pl[pl.explainer == "perm"].n.sum()))
    sm = mcv[(mcv.scope == "stratified_by_screen_margin") & (mcv.margin_type == "margin_screen")]
    for ex, nm in [("kernel", "Kernel"), ("kernel_dflt", "KernelDflt"), ("perm", "Perm")]:
        s = sm[sm.explainer == ex].sort_values("bin_lo")
        put(f"strLowP{nm}", f3(s.iloc[0].p_agree))
        put(f"strLowLo{nm}", f3(s.iloc[0].ci_lo))
        put(f"strLowHi{nm}", f3(s.iloc[0].ci_hi))
        put(f"strSecondP{nm}", f3(s.iloc[1].p_agree))
        put(f"strTopP{nm}", f3(s.iloc[-1].p_agree))
    put("nStrInst", int(sm[sm.explainer == "perm"].n.sum()))

    # ---- stratified cells
    put("nStrCells", len(st))
    put("nStrSuff", int((st.verdict == "sufficient").sum()))
    put("nStrUnd", int((st.verdict == "undecided").sum()))
    put("nStrInsuff", int((st.verdict == "insufficient").sum()))
    ss = rd("strat_selection")
    put("nStrDatasetModels", len(ss.groupby(["dataset", "model"])))
    put("strPerStratumMax", int(ss.groupby(["dataset", "model", "stratum_lo"]).size().max()))
    put("strNMin", int(st.N.min()))
    put("strNMax", int(st.N.max()))
    sundp = st[st.verdict == "undecided"]
    put("nStrUndPerm", int((sundp.explainer == "perm").sum()))
    put("nStrUndMLP", int((sundp.model == "mlp").sum()))
    put("strUndMin", f3(sundp.p_agree.min()))
    put("strUndMax", f3(sundp.p_agree.max()))
    put("nStrPermCells", int((st.explainer == "perm").sum()))

    # ---- redrawn background
    put("nRBCells", len(rb))
    put("nRBSuff", int((rb.verdict == "sufficient").sum()))
    put("nRBInsuff", int((rb.verdict == "insufficient").sum()))
    put("rbMin", f2(rb.p_agree.min()))
    put("rbMax", f2(rb.p_agree.max()))
    rv = rd("redraw_vs_fixed")
    put("nRBPairs", len(rv))
    put("nRBFixedHigher", int((rv.winner == "fixed_higher").sum()))
    put("rbDropMin", f2(-rv["diff"].max()))  # smallest drop (every difference is negative)
    assert (rv["diff"] < 0).all()
    put("rbDropMax", f2(-rv["diff"].min()))
    put("rbN", int(rb.N.min()))
    put("rbR", int(rb.R.min()))
    put("nRBDatasets", rb.dataset.nunique())
    put("rbFixedMin", f3(rv.p_fixed.min()))

    # ---- d trend
    dt = rd("dtrend")
    d6 = dt[(dt.d == 60) & dt.model.isin(["mlp", "svm"])]
    put("dTrendMinP", f3(d6.p_agree.min()))
    ru = rd("dtrend_rule")
    ru = ru[ru.in_pre_stated_rule == 1]
    put("nDRuleCells", len(ru))
    put("nDRuleMet", int(ru.rule_met.sum()))
    mp = dt[(dt.model == "mlp") & (dt.explainer == "perm")].set_index("d")
    put("dTrendPermMLPtwenty", f3(mp.loc[20, "p_agree"]))
    put("dTrendPermMLPsixty", f3(mp.loc[60, "p_agree"]))
    put("dTrendPermMLPsixtyLo", f3(mp.loc[60, "ci_lo"]))
    put("dTrendPermMLPtwentyLo", f3(mp.loc[20, "ci_lo"]))
    put("dTrendPermMLPtwentyHi", f3(mp.loc[20, "ci_hi"]))
    put("dTrendPermMLPsixtyHi", f3(mp.loc[60, "ci_hi"]))

    # ---- scaling of the run-to-run variance
    sc = rd("scaling")
    fit = sc[(sc.row_type == "fit") & (sc.x_axis == "m_random") & (sc.fit_set == "all_points")]
    pf = fit[fit.explainer == "perm"]
    put("nPermFits", len(pf))
    put("permExpMin", f2(pf.exponent.max()))  # closest to zero (printed as a signed value)
    put("permExpMax", f2(pf.exponent.min()))
    put("nPermConsistent", int(pf.consistent_with_minus1.sum()))
    kf = fit[(fit.explainer == "kernel") & (fit.fit_domain == "power_law_domain")]
    put("nKernelFits", len(kf))
    put("kernExpMin", f2(kf.exponent.max()))
    put("kernExpMax", f2(kf.exponent.min()))
    put("nKernelConsistent", int(kf.consistent_with_minus1.sum()))
    kl = fit[(fit.explainer == "kernel") & (fit.fit_domain != "power_law_domain")]
    put("nKernelLowD", len(kl))
    put("scalePointsMin", int(sc[sc.row_type == "fit"].n_points.min()))
    rng = pf.m_max / pf.m_min  # permutation fits only: the sentence is about permutation sampling
    put("scalePermRangeMin", f1(rng.min()))
    put("scalePermRangeMax", f1(rng.max()))

    # ---- budget needed
    bn = rd("budget_needed")
    put("nBudgetRows", len(bn))
    put("nBudgetReached", int(bn.reached_within_grid.sum()))
    put("nBudgetLeDefault", int((bn.m_eff_needed <= bn.default_m_eff).sum()))
    put("nBudgetLtDefault", int((bn.m_eff_needed < bn.default_m_eff).sum()))
    gx = bn[bn.m_eff_needed > bn.default_m_eff].iloc[0]
    assert gx.dataset == "german" and gx.model == "mlp" and gx.explainer == "perm"
    pp = bn[bn.explainer == "perm"]
    put("nPermLeDefault", int((pp.m_eff_needed <= pp.default_m_eff).sum()))
    put("nPermLtDefault", int((pp.m_eff_needed < pp.default_m_eff).sum()))
    put("nPermRows", len(pp))
    put("budgetGermanNeed", int(gx.m_eff_needed))
    put("budgetGermanDefault", int(gx.default_m_eff))
    put("budgetGridN", int(bn.N.min()))
    pk = bn[bn.explainer == "kernel"]
    put("kernelNeedFrac", f2((pk.m_eff_needed / pk.default_m_eff).max()))
    put("kernelNeedFracEnc", f2((pk[pk.d >= 16].m_eff_needed / pk[pk.d >= 16].default_m_eff).max()))
    put("nBudgetKernelRows", len(pk))
    # the needed budget is the smallest grid point (censored) in the rows below
    pl = pp[pp.d <= 10]
    put("nPermLowD", len(pl))
    put("permLowDNeedMin", int(pl.m_eff_needed.min()))
    put("permLowDNeedMax", int(pl.m_eff_needed.max()))
    put("permLowDDefMin", int(pl.default_m_eff.min()))
    put("permLowDDefMax", int(pl.default_m_eff.max()))

    # ---- equal compute
    ec = rd("equal_compute")
    put("nEC", len(ec))
    put("nECNone", int((ec.winner == "none_detected").sum()))
    put("nECSingle", int((ec.winner == "single").sum()))
    put("nECAvg", int((ec.winner == "averaged").sum()))
    es = ec[ec.winner == "single"]
    put("nECSinglePima", int((es.dataset == "pima").sum()))
    ep = es[es.dataset == "pima"]
    assert (ep.explainer == "kernel").all() and (ep.m_single < 254).all()
    put("nECSinglePimaSampled", int((ep.n_enum_part == 0).sum()))
    put("nECSingleOther", int((es.dataset != "pima").sum()))
    eo = es[es.dataset != "pima"]
    assert (eo.dataset == "german").all() and (eo.model == "mlp").all() and (eo.explainer == "perm").all()
    ec_ratio = ec.m_eff_part / (ec.m_eff_single / ec.k)
    assert (ec_ratio <= 1).all() and (ec_ratio >= 0.95 - 1e-9).all()
    put("nECExact", int((ec_ratio == 1).sum()))
    put("ecRatioMinPct", f1(100 * ec_ratio.min()))
    eg = eo[eo.k == 2].iloc[0]
    per = 2 * int(eg.d) + 1
    assert eg.m_eff_single % per == 0 and eg.m_eff_part % per == 0
    put("ecGermanPermsSingle", int(eg.m_eff_single // per))
    put("ecGermanPermsPart", int(eg.m_eff_part // per))
    ea = ec[ec.winner == "averaged"].iloc[0]
    put("ecAvgDiff", f3(abs(ea["diff"])))
    put("ecAvgData", ea.dataset)

    # ---- models, budgets, cost
    md = rd("models")
    put("nModelRows", len(md))
    bm = md[md.model.isin(["mlp", "svm"])]
    put("bbAucMin", f2(bm.test_auc.min()))
    put("bbAucMax", f2(bm.test_auc.max()))
    put("bbAccMin", f2(bm.test_acc.min()))
    put("bbAccMax", f2(bm.test_acc.max()))
    put("nTestGerman", int(md[md.dataset == "german"].n_test.iloc[0]))
    put("nTestPima", int(md[md.dataset == "pima"].n_test.iloc[0]))
    rt = rd("runtime")
    put("cpuHoursAll", f"{rt.wall_s.sum() / 3600:.0f}")
    put("nGridInst", int(gr.N.min()))
    put("gridRMax", int(gr.R.max()))
    put("gridRMin", int(gr.R.min()))
    return M


def render(M):
    lines = ["% Generated by make_numbers.py from analysis/results; do not edit."]
    for k in sorted(M):
        lines.append(f"\\newcommand{{\\{k}}}{{{M[k]}}}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out = os.path.join(HERE, "numbers.tex")
    text = render(build())
    if "--check" in sys.argv:
        cur = open(out).read() if os.path.exists(out) else ""
        if cur != text:
            sys.exit("numbers.tex is stale: rerun make_numbers.py")
        print("numbers.tex matches the result files")
    else:
        open(out, "w").write(text)
        print("wrote", out, len(text.splitlines()) - 1, "macros")
