"""Writes paper/numbers.tex: every number quoted in the running text of the paper, as a LaTeX macro, from the
delivered result tables (results/tables/*.csv and results/e1_bruteforce.csv, e5_anchor.json).
Conventions (the same as the delivered tables and figures):
  * independent units: Arena-55k, Arena-140k, the eight MT-Bench question categories (human and GPT-4) and the
    single NBA seasons; overlapping subsets (language, turn) are not pooled with them;
  * supported claim: cluster-bootstrap probability >= 0.95 and z > 0 (column `supported`);
  * k* is the best verified witness over the solvers (an upper bound); eps* = k*/n; ratio = k*/(z sqrt n);
  * medians are over claims, per design.
usage: python -I make_numbers.py RESULTS_DIR OUT_TEX"""
import sys, json, os
import numpy as np, pandas as pd

res, out = sys.argv[1:3]
T = lambda f: pd.read_csv(os.path.join(res, "tables", f), keep_default_na=False, na_values=[""], low_memory=False)
M = {}


def put(name, val, fmt="{:.2f}"):
    s = val if isinstance(val, str) else fmt.format(val)
    M[name] = s


def thou(x):
    return f"{int(round(x)):,}".replace(",", r"\,")


def pct(x, d=1):
    return f"{100 * x:.{d}f}\\%"


DES = ["crowd", "expert", "judge", "sports"]
e2 = T("e2_claims.csv")
e2["sup"] = e2.supported.astype(bool) & (e2.z > 0)
ind = e2[e2.dataset.isin(["arena55k", "arena140k"]) | e2.dataset.str.contains("cat=") | (e2.family == "nba")]
ADV = {"remove": "R", "flip": "F"}

# ---- scope
put("nClaimsAll", thou(len(e2[e2.adv == "remove"])), "{}")
put("nClaimsInd", thou(len(ind[ind.adv == "remove"])), "{}")
put("nDatasetsAll", e2.dataset.nunique(), "{:d}")
put("nSolvedAll", thou(len(e2)), "{}")
e0 = pd.read_csv(os.path.join(res, "e0_datasets.csv"), keep_default_na=False, na_values=[""])
for k, ds in {"MTHuman": "mt_human", "MTGPT": "mt_gpt4", "ArenaSmall": "arena55k", "ArenaLarge": "arena140k"}.items():
    put(f"vpc{k}", float(e0[e0.dataset == ds].votes_per_cluster.iloc[0]), "{:.0f}")
    r = e0[e0.dataset == ds].iloc[0]
    put(f"ltHundred{k}", pct(1 - r.pairs_ge100 / r.n_pairs, 0), "{}")
for dsg in DES:
    c = ind[(ind.adv == "remove") & (ind.design == dsg)]
    put(f"nClaims{dsg}", thou(len(c)), "{}")
    put(f"supShare{dsg}", pct(c.sup.mean(), 0), "{}")
    put(f"nUnits{dsg}", c.dataset.nunique(), "{:d}")
    for a, A in ADV.items():
        s = ind[(ind.adv == a) & (ind.design == dsg) & ind.sup]
        p = s[s.claim_type == "pair"]
        put(f"nSupPair{dsg}{A}", thou(len(p)), "{}")
        put(f"kstarPair{dsg}{A}", thou(p.k_star.median()), "{}")
        put(f"epsPair{dsg}{A}", pct(p.eps_star.median(), 2 if p.eps_star.median() < 0.01 else 1), "{}")
        put(f"zPair{dsg}{A}", p.z.median(), "{:.1f}")
        put(f"ratioPair{dsg}{A}", p.k_over_z_sqrt_n.median(), "{:.2f}")
        put(f"ratioAll{dsg}{A}", s.k_over_z_sqrt_n.median(), "{:.2f}")
        put(f"nSupAll{dsg}{A}", thou(len(s)), "{}")
put("ratioExpertOverCrowdR", ind[(ind.adv == "remove") & (ind.design == "expert") & ind.sup & (ind.claim_type == "pair")].k_over_z_sqrt_n.median()
    / ind[(ind.adv == "remove") & (ind.design == "crowd") & ind.sup & (ind.claim_type == "pair")].k_over_z_sqrt_n.median(), "{:.1f}")
# ratio min/max of 1/rho in all supported claims, as a range over designs (remove)
for a, A in ADV.items():
    s = ind[(ind.adv == a) & ind.sup]
    put(f"ratioQlo{A}", s.k_over_z_sqrt_n.quantile(.05), "{:.2f}")
    put(f"ratioQhi{A}", s.k_over_z_sqrt_n.quantile(.95), "{:.2f}")
    put(f"ratioMed{A}", s.k_over_z_sqrt_n.median(), "{:.2f}")
    put(f"nSupInd{A}", thou(len(s)), "{}")
for a, A in ADV.items():
    s = ind[(ind.adv == a) & ind.sup]
    put(f"ratioBelowOne{A}", pct((s.k_over_z_sqrt_n < 1).mean(), 1), "{}")
    for dsg in DES:
        sd = s[s.design == dsg]
        put(f"ratioBelowOne{dsg}{A}", pct((sd.k_over_z_sqrt_n < 1).mean(), 0), "{}")
        put(f"ratioMax{dsg}{A}", sd.k_over_z_sqrt_n.max(), "{:.2f}")
# the full MT-Bench datasets (human, GPT-4), which are not units of the comparison, and the size of the category units
for k, ds in {"Human": "mt_human", "GPT": "mt_gpt4"}.items():
    for a, A in ADV.items():
        f = e2[(e2.dataset == ds) & (e2.adv == a) & e2.sup & (e2.claim_type == "pair")]
        put(f"fullMT{k}K{A}", f.k_star.median(), "{:.0f}")
        put(f"fullMT{k}Eps{A}", pct(f.eps_star.median(), 1), "{}")
        put(f"fullMT{k}Ratio{A}", f.k_over_z_sqrt_n.median(), "{:.2f}")
        put(f"fullMT{k}N{A}", f.shape[0], "{:d}")
    put(f"fullMT{k}Votes", thou(e2[e2.dataset == ds].n.iloc[0]), "{}")
    cn = e2[e2.dataset.str.startswith(ds + ":cat=")].groupby("dataset").n.first()
    put(f"catVotes{k}Min", int(cn.min()), "{:d}")
    put(f"catVotes{k}Max", int(cn.max()), "{:d}")
# bootstrap interval of k* (E2b)
x = e2[e2.k_lo.notna() & e2.sup & (e2.adv == "remove")]
put("nBootK", thou(len(x)), "{}")
put("bootRelWidthMed", (x.k_hi / x.k_lo).median(), "{:.1f}")
for dsg in DES:
    xd = x[x.design == dsg]
    put(f"bootN{dsg}", thou(len(xd)), "{}")
    put(f"bootLo{dsg}", (xd.k_lo / xd.k_star).median(), "{:.2f}")
    put(f"bootHi{dsg}", (xd.k_hi / xd.k_star).median(), "{:.2f}")
put("bootWithin", pct(((x.k_star >= x.k_lo) & (x.k_star <= x.k_hi)).mean(), 0), "{}")
for dsg in DES:
    xd = x[x.design == dsg]
    put(f"bootWithin{dsg}", pct(((xd.k_star >= xd.k_lo) & (xd.k_star <= xd.k_hi)).mean(), 0), "{}")
    put(f"bootUnits{dsg}", xd.dataset.nunique(), "{:d}")
    cov = T("e2b_coverage.csv")
    cov = cov[(cov.adv == "remove") & (cov.claim_set == "all") & (cov.design == dsg)].iloc[0]
    assert cov.n_claims == len(xd) and abs(cov.share_inside - ((xd.k_star >= xd.k_lo) & (xd.k_star <= xd.k_hi)).mean()) < 1e-9, dsg

# ---- E1: exhaustive reference on small designs
b = pd.read_csv(os.path.join(res, "e1_bruteforce.csv"))
put("nBrute", len(b), "{:d}")
put("bruteKmax", int(b.exact.max()), "{:d}")
put("bruteKmed", b.exact.median(), "{:.0f}")
for c, nm in [("oneshot", "OneShot"), ("greedy_batch", "GreedyBatch"), ("greedy_single", "GreedySingle"), ("relax", "Relax"), ("rand_med", "Random")]:
    put(f"bruteOpt{nm}", pct((b[c] == b.exact).mean(), 0), "{}")
put("bruteRandExcess", (b.rand_med - b.exact).mean(), "{:.1f}")
put("bruteOneShotFail", int((~np.isfinite(b.oneshot)).sum()), "{:d}")
s = T("e1_solvers.csv")
for a, A in ADV.items():
    sa = s[s.adversary == ("remove votes" if a == "remove" else "relabel votes")]
    for m, nm in [("greedy_refit", "Greedy"), ("relaxation", "Relax"), ("one_shot", "OneShot"), ("random_supporting", "Random"), ("first_order", "FO")]:
        g = sa[sa.method == m]
        if m != "first_order":
            put(f"large{nm}Best{A}", pct((g.gap_to_best <= 1 + 1e-9).mean(), 1), "{}")
        put(f"large{nm}Gap{A}", g.gap_to_best.median(), "{:.2f}")
        if g.wall_time_s.notna().any():
            put(f"large{nm}Time{A}", g.wall_time_s.median() * 1000, "{:.0f}")
    put(f"largeRelaxBeatsGreedy{A}", pct(((sa[sa.method == "relaxation"].witness_size.values + 1e-9) < sa[sa.method == "greedy_refit"].witness_size.values).mean(), 1), "{}")
put("nLargeClaims", thou(len(s[(s.method == "greedy_refit") & (s.adversary == "remove votes")])), "{}")

# ---- E3: first-order budget over verified budget
f3 = T("f3_first_order.csv")
# the scope of Figure 3: every claim of E2 with a positive witness, supported or not; a claim whose linearised margin never
# reaches zero has no first-order budget (infinite ratio): it is counted in the share without a budget and is outside the median
f3 = f3[(f3.k_star > 0) & f3.fo_over_exact.notna()]
for a, A in ADV.items():
    g = f3[f3.adversary == ("remove votes" if a == "remove" else "relabel votes")]
    put(f"foN{A}", thou(len(g)), "{}")
    put(f"foFinite{A}", thou(np.isfinite(g.fo_over_exact).sum()), "{}")
    r = g.fo_over_exact.replace([np.inf], np.nan).dropna()
    put(f"foInf{A}", pct(np.isinf(g.fo_over_exact).mean(), 1), "{}")
    put(f"foMed{A}", r.median(), "{:.2f}")
    put(f"foMedInf{A}", np.median(g.fo_over_exact.values), "{:.2f}")
    put(f"foQlo{A}", r.quantile(.25), "{:.2f}")
    put(f"foQhi{A}", r.quantile(.75), "{:.2f}")
    put(f"foWithinTwo{A}", pct(((g.fo_over_exact >= 0.5) & (g.fo_over_exact <= 2)).mean(), 0), "{}")
    put(f"foBelowOne{A}", pct((g.fo_over_exact < 1).mean(), 0), "{}")
    for dsg in DES:
        gd = g[g.design == dsg].fo_over_exact
        put(f"foMed{dsg}{A}", gd.replace([np.inf], np.nan).dropna().median(), "{:.2f}")
        put(f"foInf{dsg}{A}", pct(np.isinf(gd).mean(), 1), "{}")
        put(f"foBelowOne{dsg}{A}", pct((gd < 1).mean(), 0), "{}")
        put(f"foWithinTwo{dsg}{A}", pct(((gd >= 0.5) & (gd <= 2)).mean(), 0), "{}")

# ---- E5: random removal and label noise on supported claims
q = T("f4_calibration.csv")
q = q[q.supported_remove.astype(bool)]
q["frac"] = q.level / q.n
nz = q[q.pert == "label_noise"]
rm = q[q.pert == "remove_random"]
put("noiseMax", nz.level.max(), "{:.2f}")
put("nCalibClaims", thou(q.claim.groupby(q.dataset).nunique().sum()), "{}")
put("calibR", int(q.R.iloc[0]), "{:d}")
for dsg in DES:
    g = nz[(nz.design == dsg) & (nz.level == nz.level.max())]
    put(f"noiseMean{dsg}", pct(g.flipprob.mean(), 1), "{}")
    put(f"noiseMaxClaim{dsg}", pct(g.flipprob.max(), 0), "{}")
    g = rm[(rm.design == dsg) & (rm.frac >= 0.4)]
    put(f"remHalfMean{dsg}", pct(g.flipprob.mean(), 1), "{}")
    put(f"remHalfMax{dsg}", pct(g.flipprob.max(), 0), "{}")
    g = nz[(nz.design == dsg) & (nz.level == 0.1)]
    put(f"noiseTenMean{dsg}", pct(g.flipprob.mean(), 2), "{}")
rm["rel"] = rm.level / rm.k_star_remove
g = rm[(rm.rel >= 1)]
put("remAboveKstarMean", pct(g.flipprob.mean(), 2), "{}")
put("remAboveKstarMax", pct(g.flipprob.max(), 0), "{}")
put("remAboveKstarSup", pct(g.groupby("claim").flipprob.max().ge(0.5).mean(), 1), "{}")
put("maxFlipRemove", pct(rm.flipprob.max(), 0), "{}")
put("maxFlipNoise", pct(nz.flipprob.max(), 0), "{}")
k50 = T("f4_k50.csv")
k50 = k50[k50.supported.astype(bool)]
put("kFiftyCensored", pct(k50.k50_censored.astype(bool).mean(), 0), "{}")
put("pFiftyCensored", pct(k50.p50_censored.astype(bool).mean(), 0), "{}")
put("remMaxFracMin", pct((k50.max_level_removal / k50.n).min(), 0), "{}")
xr = k50.max_level_removal / k50.k_star_remove
put("remMaxOverKstarMin", xr.min(), "{:.1f}")
put("remMaxOverKstarMed", xr.median(), "{:.0f}")
xn = k50.max_level_noise * k50.n / k50.k_star_flip
put("noiseOverFlipMin", xn.min(), "{:.0f}")
put("noiseOverFlipMed", xn.median(), "{:.0f}")
put("nCalibDatasets", k50.dataset.nunique(), "{:d}")
an = json.load(open(os.path.join(res, "e5_anchor.json")))
put("anchorHG", pct(an["human_vs_gpt4_disagreement"], 0), "{}")
put("anchorHH", pct(an["human_vs_human_disagreement"], 0), "{}")
put("anchorHGNoTie", pct(an["human_vs_gpt4_disagreement_excl_tie_either"], 0), "{}")
put("anchorN", thou(an["n_matched_with_gpt4"]), "{}")

# ---- E6: design comparison
mt = T("e6_matched.csv")
mt = mt[mt.adv == "remove"]
for n in (1000, 2000):
    for dsg in DES:
        g = mt[(mt.design == dsg) & (mt.n == n)]
        put(f"matchedRatio{dsg}{n}", g.ratio_med.median(), "{:.2f}")
        put(f"matchedZ{dsg}{n}", g.z_med.median(), "{:.1f}")
for dsg in DES:
    v = [mt[(mt.design == dsg) & (mt.n == n)].ratio_med.median() for n in (1000, 2000)]
    put(f"matchedRatio{dsg}Lo", min(v), "{:.2f}")
    put(f"matchedRatio{dsg}Hi", max(v), "{:.2f}")
put("matchedReps", int(mt.reps.iloc[0]), "{:d}")
dfit = T("e6_design_fit.csv")
for n in (1000, 2000):
    for dsg in DES:
        g = dfit[(dfit.n == n) & (dfit.term == dsg)].iloc[0]
        put(f"fit{dsg}{n}", np.exp(g.coef), "{:.2f}")
        put(f"fitLo{dsg}{n}", np.exp(g.ci_lo), "{:.2f}")
        put(f"fitHi{dsg}{n}", np.exp(g.ci_hi), "{:.2f}")
    g = dfit[(dfit.n == n) & (dfit.term == "log_z")].iloc[0]
    put(f"fitLogz{n}", g.coef, "{:.2f}")
    put(f"fitLogzLo{n}", g.ci_lo, "{:.2f}")
    put(f"fitLogzHi{n}", g.ci_hi, "{:.2f}")
    put(f"fitRows{n}", thou(g.n_rows), "{}")
rg = T("e6_regression.csv")
for a, A in ADV.items():
    for spec, tag in [("design + log z", "Z"), ("design + log z + log n", "ZN")]:
        g = rg[(rg.adv == a) & (rg.spec == spec)]
        for dsg in DES:
            r = g[g.term == dsg].iloc[0]
            put(f"reg{tag}{dsg}{A}", np.exp(r.coef), "{:.2f}")
            put(f"reg{tag}Lo{dsg}{A}", np.exp(r.ci_lo), "{:.2f}")
            put(f"reg{tag}Hi{dsg}{A}", np.exp(r.ci_hi), "{:.2f}")
        r = g[g.term == "log_z"].iloc[0]
        put(f"reg{tag}Logz{A}", r.coef, "{:.2f}")
        put(f"reg{tag}LogzLo{A}", r.ci_lo, "{:.2f}")
        put(f"reg{tag}LogzHi{A}", r.ci_hi, "{:.2f}")
        if tag == "ZN":
            r = g[g.term == "log_n"].iloc[0]
            put(f"regLogn{A}", r.coef, "{:.2f}")
            put(f"regLognLo{A}", r.ci_lo, "{:.2f}")
            put(f"regLognHi{A}", r.ci_hi, "{:.2f}")
    put(f"regClaims{A}", thou(g.n_claims.iloc[0]), "{}")
    put(f"regUnits{A}", int(g.n_datasets.iloc[0]), "{:d}")
put("regBootValid", pct(rg[(rg.adv == "remove") & (rg.spec == "design + log z")].boot_valid_share.iloc[0], 0), "{}")
put("regBootDropped", pct(1 - rg[(rg.adv == "remove") & (rg.spec == "design + log z")].boot_valid_share.iloc[0], 0), "{}")
ea = T("e6a_summary.csv")
for var, vn in [("all", "All"), ("one_vote", "One")]:
    for a, A in ADV.items():
        for typ in ("pair",):
            for qn, nm in [("d_logratio", "Ratio"), ("d_logz", "Z"), ("d_logk", "K")]:
                r = ea[(ea.adv == a) & (ea.variant == var) & (ea.type == typ) & (ea.quantity == qn)].iloc[0]
                put(f"six{vn}{nm}{A}", np.exp(r["mean"]), "{:.2f}")
                put(f"six{vn}{nm}Lo{A}", np.exp(r.ci_lo), "{:.2f}")
                put(f"six{vn}{nm}Hi{A}", np.exp(r.ci_hi), "{:.2f}")
                put(f"six{vn}ShareGPT{nm}{A}", pct(r.share_gpt4_larger, 0), "{}")
        put(f"six{vn}Pairs", int(r.n_claims), "{:d}")
_six = [np.exp(ea[(ea.adv == a) & (ea.variant == v) & (ea.type == "pair") & (ea.quantity == "d_logratio")].iloc[0]["mean"]) for a in ADV for v in ("all", "one_vote")]
put("sixRangeMin", min(_six), "{:.2f}")
put("sixRangeMax", max(_six), "{:.2f}")
put("sixReps", int(ea[ea.variant == "one_vote"].reps.iloc[0]), "{:d}")

# ---- E7: scaling in n
sl = T("f5_slopes.csv")
sl = sl[sl.adv == "remove"]
for q_, nm in [("slope_logk", "K"), ("slope_logeps", "Eps"), ("slope_logz", "Z")]:
    g = sl[sl.quantity == q_]
    put(f"slope{nm}Min", g["median"].min(), "{:.2f}")
    put(f"slope{nm}Max", g["median"].max(), "{:.2f}")
put("slopeClaimsMin", int(sl.n_claims.min()), "{:d}")
put("slopeClaimsMax", int(sl.n_claims.max()), "{:d}")
sc = T("f5_scaling.csv")
sc = sc[sc.adv == "remove"]
put("scaleLevelsMin", f"{sc.n_sub.min():.0f}", "{}")
put("scaleReps", int(sc.reps.max()), "{:d}")
put("scaleDatasets", sc.dataset.nunique(), "{:d}")

# ---- E9: injection
import glob
e9 = pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(res, "e9", "*.csv"))])
e9 = e9[np.isfinite(e9.kstar_remove) & (e9.kstar_remove > 0)]
put("injClaims", thou(len(e9)), "{}")
for col, nm in [("k_inject_target", "Target"), ("k_inject_any", "Any"), ("k_inject_h2h", "Hh")]:
    r = (e9[col] / e9.kstar_remove).replace([np.inf], np.nan).dropna()
    put(f"inj{nm}Med", r.median(), "{:.2f}")
    put(f"inj{nm}Q", r.quantile(.9), "{:.2f}")
    put(f"inj{nm}N", thou(len(r)), "{}")
put("injDatasets", e9.dataset.nunique(), "{:d}")

# ---- E4, E8
em = T("e4_models.csv")
sp = em[em.kind == "spearman"].set_index("predictor").spearman
put("eFourTieShare", sp["tie_share"], "{:.2f}")
put("eFourVotes", sp["votes_per_cluster"], "{:.2f}")
put("eFourCond", sp["hess_cond"], "{:.2f}")
put("eFourCov", sp["pair_coverage_ge10"], "{:.2f}")
lo = em[em.kind == "leave_one_family_out"]
put("eFourRtwoMin", lo.r2_heldout.min(), "{:.1f}")
put("eFourMeanMin", lo.r2_train_mean_only.min(), "{:.1f}")
put("eFourMeanMax", lo.r2_train_mean_only.max(), "{:.1f}")
put("eFourRtwoMax", lo.r2_heldout.max(), "{:.1f}")
put("eFourFams", len(lo), "{:d}")
put("eFourRhoN", thou(em[em.kind == "spearman"].n.max()), "{}")
rb = T("e8_robust.csv")
lam = rb[rb.spec.str.startswith("ridge")]
put("lamKRatioMin", lam.median_k_ratio.min(), "{:.2f}")
put("lamKRatioMax", lam.median_k_ratio.max(), "{:.2f}")
assert M["lamKRatioMin"] == M["lamKRatioMax"], "the ridge-strength ratios no longer coincide at two decimals: write the range"
put("lamSpearmanMin", lam.spearman_k.min(), "{:.3f}")
nt = rb[rb.spec.str.startswith("ties")]
put("noTieRatioMin", nt.median_k_ratio.min(), "{:.2f}")
put("noTieRatioMax", nt.median_k_ratio.max(), "{:.2f}")
put("noTieSpearmanMin", nt.spearman_k.min(), "{:.2f}")
ic = T("e8_iid_vs_cluster.csv")
for fam in ic.family.unique():
    g = ic[(ic.family == fam) & (ic.claim_type == "pair")]
    put(f"zRatio{ {'arena55k': 'ArenaSmall', 'arena140k': 'ArenaLarge', 'mt_human': 'MTHuman', 'mt_gpt4': 'MTGPT', 'nba': 'NBA'}[fam]}", g.median_z_over_z_iid.iloc[0], "{:.2f}")

# ---- E1 certified lower bound on the 6-model MT-Bench designs
import glob as _glob
_ct = {}
for _f in _glob.glob(os.path.join(res, "e1_certify", "mt_*__*.csv")):
    _b = os.path.basename(_f).rsplit("__", 1)[0]
    if "=" not in _b and _b in ("mt_human", "mt_gpt4"):
        _ct.setdefault(_b, []).append(pd.read_csv(_f).budget_T)
put("certTHuman", int(pd.concat(_ct["mt_human"]).max()), "{:d}")
put("certTGPT", int(pd.concat(_ct["mt_gpt4"]).max()), "{:d}")
co = T("e1_certify_overall.csv")
put("certDesigns", int(co.n_designs.iloc[0]), "{:d}")
put("certRows", thou(co.n_claims.sum()), "{}")
put("certExact", thou(co.n_exact.sum()), "{}")
put("certExactShare", pct(co.n_exact.sum() / co.n_claims.sum(), 0), "{}")
for a, A in ADV.items():
    r = co[co.adv == a].iloc[0]
    put(f"certExact{A}", pct(r.frac_exact, 0), "{}")
    put(f"certLbUb{A}", r.median_lb_over_ub, "{:.2f}")
    put(f"certClaims{A}", thou(r.n_claims), "{}")

# ---- rank-rule claim class (top-10 models per dataset; remove adversary unless marked F)
ru = T("rule_summary.csv")
FAM = {"arena55k": "ArenaSmall", "arena140k": "ArenaLarge", "mt_human": "MTHuman", "mt_gpt4": "MTGPT", "nba": "NBA"}
for a, A in ADV.items():
    for fam, nm in FAM.items():
        r = ru[(ru.family == fam) & (ru.adv == a)].iloc[0]
        put(f"rule{nm}K{A}", r.kstar_med, "{:.0f}")
        put(f"rule{nm}Eps{A}", pct(r.eps_med, 2 if r.eps_med < 0.01 else 1), "{}")
        put(f"rule{nm}Ratio{A}", r.ratio_med, "{:.2f}")
        put(f"rule{nm}Models{A}", int(r.models), "{:d}")
        put(f"rule{nm}Witness{A}", int(r.with_witness), "{:d}")
        put(f"rule{nm}BootDiff{A}", pct(r.boot_rank_differs, 0), "{}")
        put(f"rule{nm}Worse{A}", pct(r.worse_at_witness_boot, 0), "{}")
_w = ru[ru.adv == "remove"].worse_at_witness_boot
put("ruleWorseMin", pct(_w.min(), 0), "{}")
put("ruleWorseMax", pct(_w.max(), 0), "{}")
put("ruleSeRatioMin", ru.se_ratio_med.min(), "{:.2f}")
put("ruleSeRatioMax", ru.se_ratio_med.max(), "{:.2f}")
put("ruleModelsAll", thou(ru[ru.adv == "remove"].models.sum()), "{}")
put("ruleWitnessAll", thou(ru[ru.adv == "remove"].with_witness.sum()), "{}")

# ---- E6a-ii: Arena-55k battles labelled by 17 LLM judges and by the crowd
ar = T("e6a_arena_summary.csv")
put("judgeN", ar.source.nunique(), "{:d}")
put("judgeBattles", thou(ar.n_battles.iloc[0]), "{}")
put("judgeClaims", int(ar.claims.iloc[0]), "{:d}")
put("judgeCrowdTie", pct(ar.tie_share_crowd.iloc[0], 0), "{}")
put("judgeTieMin", pct(ar.tie_share.min(), 1), "{}")
put("judgeTieMax", pct(ar.tie_share.max(), 0), "{}")
put("judgeAgreeMin", pct(ar.label_agree.min(), 0), "{}")
put("judgeAgreeMax", pct(ar.label_agree.max(), 0), "{}")
for a, A in ADV.items():
    g = ar[ar.adv == a]
    rr = g.ratio_judge_med / g.ratio_crowd_med
    put(f"judgeRatioMin{A}", rr.min(), "{:.2f}")
    put(f"judgeRatioMax{A}", rr.max(), "{:.2f}")
    put(f"judgeRatioAbs{A}Min", g.ratio_judge_med.min(), "{:.2f}")
    put(f"judgeRatioAbs{A}Max", g.ratio_judge_med.max(), "{:.2f}")
    put(f"judgeRatioCrowd{A}", g.ratio_crowd_med.median(), "{:.2f}")
    put(f"judgeAbove{A}", int((rr > 1).sum()), "{:d}")
    put(f"judgeSpearmanZMin{A}", g.spearman_z.min(), "{:.2f}")
    put(f"judgeSpearmanZMax{A}", g.spearman_z.max(), "{:.2f}")
# tie-handled variant: the battles where the crowd and all judges give a decision
an = T("e6a_arena_notie_summary.csv")
put("judgeNtBattles", thou(an.n_battles.iloc[0]), "{}")
put("judgeNtAgreeMin", pct(an.label_agree.min(), 0), "{}")
put("judgeNtAgreeMax", pct(an.label_agree.max(), 0), "{}")
for a, A in ADV.items():
    g = ar[ar.adv == a]
    h = an[an.adv == a]
    rr = g.ratio_judge_med / g.ratio_crowd_med
    rn = h.ratio_judge_med / h.ratio_crowd_med
    assert np.allclose(rn, h.factor_ratio) and np.allclose(rr, g.factor_ratio)
    put(f"judgeFullMed{A}", rr.median(), "{:.2f}")
    put(f"judgeNtMed{A}", rn.median(), "{:.2f}")
    put(f"judgeNtMin{A}", rn.min(), "{:.2f}")
    put(f"judgeNtMax{A}", rn.max(), "{:.2f}")
    put(f"judgeNtCrowd{A}", h.ratio_crowd_med.median(), "{:.2f}")
    put(f"judgeNtAbs{A}Min", h.ratio_judge_med.min(), "{:.2f}")
    put(f"judgeNtAbs{A}Max", h.ratio_judge_med.max(), "{:.2f}")
g = an[an.adv == "remove"]
put("judgeAgreeRho", g.label_agree.corr(g.ratio_judge_med / g.ratio_crowd_med, method="spearman"), "{:.2f}")
g = ar[ar.adv == "remove"]
put("judgeTieRatioRho", g.tie_share.corr(g.ratio_judge_med / g.ratio_crowd_med, method="spearman"), "{:.2f}")

# ---- cross-cutting summaries used by the abstract and introduction
_pr = lambda d: ind[(ind.adv == "remove") & (ind.design == d) & ind.sup & (ind.claim_type == "pair")].k_over_z_sqrt_n.median()
put("ratioSportsOverCrowdR", _pr("sports") / _pr("crowd"), "{:.1f}")
put("noiseMeanMax", pct(max(nz[(nz.design == d) & (nz.level == nz.level.max())].flipprob.mean() for d in DES), 1), "{}")
put("remHalfDatasetMax", pct(rm[rm.frac >= 0.4].groupby("dataset").flipprob.mean().max(), 1), "{}")
put("remHalfClaimMax", pct(rm[rm.frac >= 0.4].flipprob.max(), 1), "{}")
put("noiseDatasetMax", pct(nz[nz.level == nz.level.max()].groupby("dataset").flipprob.mean().max(), 1), "{}")
put("noiseClaimMax", pct(nz[nz.level == nz.level.max()].flipprob.max(), 1), "{}")
put("remHalfMeanMax", pct(max(rm[(rm.design == d) & (rm.frac >= 0.4)].flipprob.mean() for d in DES), 1), "{}")
_f = [np.exp(ea[(ea.adv == a) & (ea.variant == v) & (ea.type == "pair") & (ea.quantity == "d_logratio")].iloc[0]["mean"]) for a in ADV for v in ("all", "one_vote")]
_j = [ar[ar.adv == a].ratio_judge_med / ar[ar.adv == a].ratio_crowd_med for a in ADV]
_n = [an[an.adv == a].factor_ratio for a in ADV]
_all = _f + [float(x) for s_ in _j + _n for x in s_]
put("labelFactorMax", max(max(_all), 1 / min(_all)), "{:.1f}")

# ---- light-tailed reference of the ratio (E10): same supported pair claims of the independent units
e10 = T("e10_light_tail.csv")
e10c = T("e10_claims.csv")
for a, A in ADV.items():
    for dsg in DES:
        r = e10[(e10.adv == a) & (e10.design == dsg)].iloc[0]
        assert abs(r.ratio_kstar - float(M[f"ratioPair{dsg}{A}"])) < 0.006, (a, dsg, r.ratio_kstar)
        put(f"refObs{dsg}{A}", r.ratio_kstar, "{:.2f}")
        put(f"refGauss{dsg}{A}", r.ratio_gauss, "{:.2f}")
        put(f"refLaplace{dsg}{A}", r.ratio_laplace, "{:.2f}")
        put(f"refFactor{dsg}{A}", r.median_gauss_over_kstar, "{:.1f}")
        put(f"refBelow{dsg}{A}", pct(r.share_obs_below_gauss, 0), "{}")
        put(f"refInf{dsg}{A}", pct(1 - r.share_gauss_finite, 0), "{}")
        put(f"refKurt{dsg}{A}", r.median_excess_kurtosis, "{:.0f}")
    put(f"refNClaims{A}", thou(e10[(e10.adv == a) & (e10.design == "all")].n_claims.iloc[0]), "{}")
_r = e10[(e10.adv == "remove") & (e10.design != "all")]
assert (_r.share_obs_below_gauss == 1).all()
put("refFactorMinR", _r.median_gauss_over_kstar.min(), "{:.1f}")
put("refFactorMaxR", _r.median_gauss_over_kstar.max(), "{:.1f}")
_f = e10[(e10.adv == "flip") & (e10.design != "all")]
put("refBelowFlipMinDesigns", pct(_f.share_obs_below_gauss.min(), 0), "{}")
# like-for-like with the first-order reference: k_fo against k_gauss, over the claims where both are finite
for a, A in ADV.items():
    for dsg in DES:
        g = e10c[(e10c.adv == a) & (e10c.design == dsg)]
        both = np.isfinite(g.kfo_e10) & np.isfinite(g.k_gauss)
        h = g[both]
        r = e10[(e10.adv == a) & (e10.design == dsg)].iloc[0]
        assert abs((h.k_gauss / h.kfo_e10).median() - r.median_gauss_over_kfo) < 0.006, (a, dsg)
        put(f"refFo{dsg}{A}", r.median_gauss_over_kfo, "{:.1f}")
        put(f"refFoBelow{dsg}{A}", pct((h.kfo_e10 < h.k_gauss).mean(), 0), "{}")
        put(f"refFoBoth{dsg}{A}", pct(both.mean(), 0), "{}")
        put(f"refFoNone{dsg}{A}", pct(1 - np.isfinite(g.kfo_e10).mean(), 0), "{}")
# median first-order ratio k_fo/(z sqrt n), supported pair claims of the independent units with a finite k_fo, removal
for dsg in DES:
    p = ind[(ind.adv == "remove") & (ind.design == dsg) & ind.sup & (ind.claim_type == "pair") & np.isfinite(ind.kfo)]
    put(f"foRatioPair{dsg}R", (p.kfo / (p.z * np.sqrt(p.n))).median(), "{:.2f}")
_o = e10[(e10.adv == "remove") & e10.design.isin(["expert", "judge"])].median_gauss_over_kfo
put("refFoExpJudgeMinR", _o.min(), "{:.1f}")
put("refFoExpJudgeMaxR", _o.max(), "{:.1f}")
_o = e10[(e10.adv == "flip") & e10.design.isin(["expert", "judge"])].median_gauss_over_kfo
put("refFoExpJudgeMinF", _o.min(), "{:.1f}")
put("refFoExpJudgeMaxF", _o.max(), "{:.1f}")

with open(out, "w") as f:
    f.write("% generated by scripts/make_numbers.py from results/; do not edit\n")
    for k in sorted(M):
        name = k.replace("1000", "Ka").replace("2000", "Kb")  # control sequence names hold letters only
        assert name.isalpha(), name
        f.write(f"\\newcommand{{\\{name}}}{{{M[k]}\\xspace}}\n")
print(len(M), "macros ->", out)
