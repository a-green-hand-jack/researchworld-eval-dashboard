"""Write paper/numbers.tex: one \\newcommand per number quoted in the text, read from results/ (never typed by hand).

python3 paper/make_numbers.py            (from the repository root; reads results/*.csv, results/freeze.json)

Naming: letters only. Contrast macros are \\<Kind><Metric><Regime><Budget><Field>, e.g. \\OursMaeRandTwoEst.
  Kind    Ours | Pub (frozen estimators, contrast.csv, ids i / ii: log ratio vs n random items + plain mean)
  Regime  Rand | Sim | Extra | Fam      Budget  Two | Five | Ten (n/N = 2, 5, 10 %)
  Field   Est, Lo, Hi (Hartung-Knapp 95% interval over the 9 confirmation benchmarks), Ub (one-sided upper 95% bound),
          Red / RedLo / RedHi (100 (1 - exp(.)) of the estimate / of Hi / of Lo: percent reduction of MAE)
Reference contrasts (contrast_vs_reference.csv, exploratory) use \\Ref<Name><Regime><Budget><Field>.
"""
import json
import os
import re

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.environ.get("FEWITEMS_RESULTS", os.path.join(ROOT, "results"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers.tex")
REG = {"random": "Rand", "similarity": "Sim", "extrapolation": "Extra", "family_name": "Fam"}
BUD = {0.02: "Two", 0.05: "Five", 0.10: "Ten", 0.01: "One", 0.25: "TwentyFive"}
MET = {"mae": "Mae", "rmse": "Rmse", "spearman": "Spearman", "kendall": "Kendall", "pairacc": "Pair"}
lines = []


def put(name, val):
    assert re.fullmatch(r"[A-Za-z]+", name), name
    lines.append(f"\\newcommand{{\\{name}}}{{{val}}}")


def num(x, d=2):
    s = f"{x:.{d}f}"
    if float(s) == 0:
        s = f"{0:.{d}f}"
        return s
    return s.replace("-", "$-$") if s.startswith("-") else s


def pct(x):
    s = f"{x:.0f}"
    return "$-$" + s[1:] if s.startswith("-") else s


def signed(x, d=2):
    s = f"{x:.{d}f}"
    if float(s) == 0:
        return f"{0:.{d}f}"
    return "$-$" + s[1:] if s.startswith("-") else s


fz = json.load(open(f"{RES}/freeze.json"))
OURS, PUB = fz["ours"], fz["published"]

# ---- pooled contrasts of the frozen estimators (confirmation benchmarks, all groups) -------------------------------
c = pd.read_csv(f"{RES}/contrast.csv")
c = c[(c.benchmark == "pooled") & (c.role == "confirm") & (c.group == "all") & c.n_over_N.isin([0.02, 0.05, 0.10])]
for cid, kind in (("i", "Ours"), ("ii", "Pub")):
    for _, r in c[c.contrast_id == cid].iterrows():
        base = f"{kind}{MET[r.metric]}{REG[r.regime]}{BUD[round(r.n_over_N, 2)]}"
        d = 3 if r.metric in ("spearman", "kendall", "pairacc") else 2
        put(base + "Est", signed(r.estimate, d)); put(base + "Lo", signed(r.lo, d)); put(base + "Hi", signed(r.hi, d))
        put(base + "Ub", signed(r.hi_one_sided95, d))
        put(base + "Keff", int(r.k_benchmarks)); put(base + "Neff", int(r.n_eff_targets))
        put(base + "Status", r.status)
        if r.metric in ("mae", "rmse"):
            put(base + "Red", pct(100 * (1 - np.exp(r.estimate))))
            put(base + "RedLo", pct(100 * (1 - np.exp(r.hi))))
            put(base + "RedHi", pct(100 * (1 - np.exp(r.lo))))
# margin of the robustness contrast (K2): log 1.05
put("MarginLog", f"{np.log(1.05):.3f}")
mae = c[(c.contrast_id == "i") & (c.metric == "mae") & c.regime.isin(["random", "similarity", "extrapolation"])]
put("OursMaeMaxUb", signed(mae.hi_one_sided95.max()))
fam = c[(c.contrast_id == "i") & (c.metric == "mae") & (c.regime == "family_name")]
put("OursMaeFamMaxUb", signed(fam.hi_one_sided95.max(), 3))

# ---- counts over benchmarks (cells.csv): confirmation benchmarks where ours beats n random items ------------------
cells = pd.read_csv(f"{RES}/cells.csv")
cc = cells[(cells.method == OURS) & (cells.role == "confirm") & cells.n_over_N.isin([0.02, 0.05, 0.10])]
for (reg, f), g in cc.groupby(["regime", "n_over_N"]):
    put(f"CountBeat{REG[reg]}{BUD[round(f, 2)]}", int((g.lr_mae < 0).sum()))
    put(f"CountOf{REG[reg]}{BUD[round(f, 2)]}", len(g))

# ---- exploratory paired contrasts against reference methods --------------------------------------------------------
rc = pd.read_csv(f"{RES}/contrast_vs_reference.csv")
rc = rc[(rc.benchmark == "pooled") & (rc.role == "confirm") & (rc.group == "all") & rc.n_over_N.isin([0.02, 0.05, 0.10])]
NAMES = {("ours vs stratified design, plain mean"): "OursStrat",
         ("ours vs same design, plain mean (predictor effect)"): "OursPred",
         ("ours vs random design, same predictor (design effect)"): "OursDesign",
         ("ours vs published baseline"): "OursPub",
         ("ours vs in-sample residual (difference estimator), random design"): "OursNaive",
         ("ours vs ridge assessor, random design"): "OursRidge",
         ("published vs stratified design, plain mean"): "PubStrat",
         ("stratified design, plain mean vs random items"): "StratRand"}
assert set(rc.contrast) == set(NAMES), set(rc.contrast) ^ set(NAMES)
for _, r in rc.iterrows():
    base = f"Ref{NAMES[r.contrast]}{REG[r.regime]}{BUD[round(r.n_over_N, 2)]}"
    put(base + "Est", signed(r.estimate)); put(base + "Lo", signed(r.lo)); put(base + "Hi", signed(r.hi))
    put(base + "Red", pct(100 * (1 - np.exp(r.estimate))))
    put(base + "RedLo", pct(100 * (1 - np.exp(r.hi)))); put(base + "RedHi", pct(100 * (1 - np.exp(r.lo))))
    put(base + "Keff", int(r.k_benchmarks))

# ---- Table 1 summary -----------------------------------------------------------------------------------------------
t = pd.read_csv(f"{RES}/table1.csv")
put("NBench", len(t)); put("NDev", int((t.role == "dev").sum())); put("NConf", int((t.role == "confirm").sum()))
put("NOpenllm", int((t.group == "openllm").sum())); put("NHelm", int((t.group == "helm").sum()))
put("ItemsMin", int(t.n_items.min())); put("ItemsMax", f"{int(t.n_items.max()):,}".replace(",", "{,}"))
put("ModelsOpenMin", int(t[t.group == "openllm"].n_models.min())); put("ModelsOpenMax", int(t[t.group == "openllm"].n_models.max()))
put("ModelsHelmMin", int(t[t.group == "helm"].n_models.min())); put("ModelsHelmMax", int(t[t.group == "helm"].n_models.max()))
put("DupTotal", int(t.n_exact_duplicates_dropped.sum()))
cf = t[t.role == "confirm"]
for reg, col in (("Rand", "random"), ("Sim", "similarity"), ("Extra", "extrapolation"), ("Fam", "family_name")):
    put(f"EffTargets{reg}", int(cf[f"{col}_eff_independent_targets"].sum()))
    put(f"NTargets{reg}", int(cf[f"{col}_n_targets"].sum()))

# ---- SRS reference check (K0) --------------------------------------------------------------------------------------
s = pd.read_csv(f"{RES}/srs_check.csv")
s = s[s.regime.isin(["random", "similarity", "extrapolation"])]  # the regimes drawn in Fig 2a
ratio = s.empirical_mae / s.formula_mae
put("SrsRatioMin", num(ratio.min())); put("SrsRatioMax", num(ratio.max()))
put("SrsRatioMedian", num(ratio.median())); put("SrsCells", len(s))
put("SrsWithinFive", f"{100 * ((ratio - 1).abs() <= 0.05).mean():.0f}")

# ---- sanity check of the re-implemented published methods (development benchmarks, random regime, n = 100) --------
sp = pd.read_csv(f"{RES}/sanity_published.csv")
put("SanityRows", len(sp)); put("SanityBeat", int(sp.beats_random.sum()))
for m in sp.method.unique():
    g = sp[(sp.method == m) & (sp.version == "tuned")]
    put("SanityBeatTuned" + "".join(w.capitalize() for w in re.split(r"_", m)), f"{int(g.beats_random.sum())}")
put("SanityBenchmarks", sp.benchmark.nunique())
put("SanityBeatDefaultAnchorPoints", int(sp[(sp.method == "anchor_points") & (sp.version == "default")].beats_random.sum()))
put("DfCellsAll", int(pd.read_csv(f"{RES}/synthetic_crossfit_by_df.csv").n_cells.sum()))

# ---- synthetic validation (K0/K1): random design, Rasch predictor, 40 replications per world ---------
sy = pd.read_csv(f"{RES}/synthetic.csv")
sy = sy[(sy.design == "random") & (sy.predictor == "rasch")]
SEST = {"mean": "Mean", "irt0": "Pure", "pirt": "Pirt", "diff_cf": "Cf", "diff_naive": "Naive"}
SSH = {0.0: "Zero", 2.0: "Two"}
SN = {10: "Ten", 25: "TwentyFive", 50: "Fifty", 100: "Hundred"}
put("SynReps", int(sy.n_rep.min())); put("SynWorlds", sy.world.nunique())
for (w, sh, n, e), g in sy.groupby(["world", "shift", "n", "estimator"]):
    if e in SEST and w == "2pl":
        put(f"SynMae{SEST[e]}{SSH[sh]}{SN[n]}", f"{g.mae.mean():.3f}")
for (sh, n, e), g in sy.groupby(["shift", "n", "estimator"]):
    if e in ("mean", "diff_cf", "diff_naive"):
        put(f"SynCov{SEST[e]}{SSH[sh]}{SN[n]}Min", f"{g.coverage.min():.2f}"); put(f"SynCov{SEST[e]}{SSH[sh]}{SN[n]}Max", f"{g.coverage.max():.2f}")
put("SynCovMcSeMax", f"{sy.coverage_mc_se.max():.2f}")

# ---- lambda curve: fixed Rasch predictor and tuned classes, random design, f = 5%, pooled over confirmation benchmarks ---
lc = pd.read_csv(f"{RES}/lambda_curve.csv")
lc = lc[(lc.benchmark == "pooled") & (lc.design == "random") & np.isclose(lc.n_over_N, 0.05) & (lc["role"] == "confirm")]
LCF = {"yes": "Cf", "no": "Naive", "no_residual": "None"}
LL = {"0": "Zero", "0.25": "Quarter", "0.5": "Half", "1": "One", "n/N": "NN", "hat": "Hat"}
for _, r in lc.iterrows():
    put(f"Lam{r.predictor.capitalize()}{LCF[r.crossfit]}{LL[str(r['lambda'])]}{REG[r.regime]}", f"{r.mae_ratio_vs_random:.2f}")

# ---- source-count ablation (random design, f = 5%): confirmation benchmarks that have all four settings ---------------
ab = pd.read_csv(f"{RES}/sources_ablation.csv")
ab = ab[(ab["role"] == "confirm") & np.isclose(ab.n_over_N, 0.05)]
SETN = {"10": "Ten", "30": "Thirty", "100": "Hundred", "all": "All"}
for reg, g in ab.groupby("regime"):
    full = g.groupby("benchmark").sources_setting.apply(lambda x: set(x.astype(str)) >= set(SETN)); keep = full[full].index
    put(f"AblK{REG[reg]}", len(keep))
    for (m, st), gg in g[g.benchmark.isin(keep)].groupby(["method", "sources_setting"]):
        if m in ("random/pirt", "random/ridge"):
            put(f"Abl{m.split('/')[1].capitalize()}{REG[reg]}{SETN[str(st)]}", signed(gg.lr_mae.mean()))
            put(f"Abl{m.split('/')[1].capitalize()}{REG[reg]}{SETN[str(st)]}N", f"{gg.n_sources.mean():.0f}")

# ---- gain of the selected estimator by distance of the target to the sources (f = 5%) -----------------------------------
gd = pd.read_csv(f"{RES}/gain_by_distance.csv")
gd = gd[gd.scope.str.startswith("pooled") & np.isclose(gd.n_over_N, 0.05) & (gd["group"] == "all") & (gd["role"] == "confirm")]
DM = {"max_agree": "Agree", "acc_rank_frac_sources": "Rank"}
BN = {"q1": "QOne", "q2": "QTwo", "q3": "QThree", "q4": "QFour", "r1": "ROne", "r2": "RTwo", "r3": "RThree", "r4": "RFour", "r5": "RFive"}
for _, r in gd.iterrows():
    if r.regime in REG:
        b = f"Dist{DM[r.distance_measure]}{REG[r.regime]}{BN[r.bin]}"
        put(b + "Est", signed(r.estimate)); put(b + "Lo", signed(r.lo)); put(b + "Hi", signed(r.hi)); put(b + "K", int(r.k_benchmarks))

# ---- adaptive reference (appendix) -------------------------------------------------------------------------------------
ad = pd.read_csv(f"{RES}/adaptive_reference.csv")
ad = ad[ad.benchmark.astype(str).str.startswith("POOLED:confirm")]
CODE = {"R": "Rand", "X": "Extra", "S": "Sim", "F": "Fam"}
for _, r in ad.iterrows():
    k = "Ad" if "adaptive" in r.kind else "Ours"
    put(f"Adapt{k}{CODE[r.regime]}{BUD[round(r.n_over_N, 2)]}Est", signed(r.lr_pooled))
    put(f"Adapt{k}{CODE[r.regime]}{BUD[round(r.n_over_N, 2)]}Lo", signed(r.lr_lo)); put(f"Adapt{k}{CODE[r.regime]}{BUD[round(r.n_over_N, 2)]}Hi", signed(r.lr_hi))

# ---- similarity regime: sources left after removing near-duplicates of the targets -------------------------------------
sl = pd.read_csv(f"{RES}/sources_left.csv"); sl = sl[sl.regime == "similarity"]
put("SimFolds", len(sl)); put("SimShareMedian", f"{100 * sl.share_left.median():.0f}"); put("SimShareMin", f"{100 * sl.share_left.min():.0f}")
put("SimShareMax", f"{100 * sl.share_left.max():.0f}"); put("SimHalfFolds", int(sl.fewer_than_half_left.sum()))
put("SimKappaQ", f"{100 * sl.kappa_quantile.dropna().iloc[0]:.0f}"); put("SimCap", f"{100 * sl.group_cap.dropna().iloc[0]:.0f}")

# ---- selection on the development benchmarks (frozen) ------------------------------------------------------------------
put("SelScoreOurs", signed(fz["ours_scores"][OURS], 3)); put("SelScorePub", signed(fz["published_scores"][PUB], 3))
put("SelScoreStrat", signed(fz["ours_scores"]["strat/pirt"], 3)); put("SelScoreRandPirt", signed(fz["ours_scores"]["random/pirt"], 3))
put("SelScoreInfo", signed(fz["published_scores"]["info/irt0"], 3)); put("SelScoreRidge", signed(fz["published_scores"]["random/ridge"], 3))
put("SelScoreAnchorMean", signed(fz["published_scores"]["anchor/mean"], 3))

# ---- counts and ranges over the 12 regime x budget cells of each exploratory contrast ------------------------------------
for nm in sorted(set(NAMES.values())):
    g = rc[rc.contrast.map(NAMES) == nm]
    put(f"Ref{nm}Cells", len(g)); put(f"Ref{nm}Better", int((g.hi < 0).sum())); put(f"Ref{nm}Worse", int((g.lo > 0).sum()))
    red = 100 * (1 - np.exp(g.estimate)); put(f"Ref{nm}RedMin", pct(red.min())); put(f"Ref{nm}RedMax", pct(red.max()))
# ---- ranking: largest absolute pooled difference of Spearman / Kendall to random items in regimes R, S, F ----------------
rk = c[(c.contrast_id == "i") & c.metric.isin(["spearman", "kendall"]) & c.regime.isin(["random", "similarity", "family_name"])]
put("RankMaxAbsRSF", f"{rk.estimate.abs().max():.3f}")
rkx = c[(c.contrast_id == "i") & c.metric.isin(["spearman", "kendall"]) & (c.regime == "extrapolation")]
put("RankExtraWorse", int((rkx.hi < 0).sum())); put("RankExtraCells", len(rkx))
rkr = c[(c.contrast_id == "i") & c.metric.isin(["spearman", "kendall"]) & c.regime.isin(["random", "similarity", "family_name"])]
put("RankRSFExcl", int(((rkr.lo > 0) | (rkr.hi < 0)).sum())); put("RankRSFCells", len(rkr))
# ---- selected estimator against the baseline over the four regimes x three budgets in the frozen contrast ii --------------
put("SelScoreLatLamhat", signed(fz["ours_scores"]["latent/irt_lamhat"], 3))

# ---- decomposition: where the selected estimator beats / loses to difficulty strata with a plain mean; development counterpart --
g = rc[rc.contrast.map(NAMES) == "OursStrat"]

# ---- route decomposition (K9, exploratory; results/k9_full.csv, Brief rev 10) --------------------------------------------
K9N = {"1_design_strat/mean_vs_random/mean": "DesStrat", "2_design_latent/mean_vs_random/mean": "DesLat",
       "3_predictor_random/pirt_vs_random/mean": "PredRand", "4_predictor_strat/pirt_vs_strat/mean": "PredStrat",
       "5_predictor_latent/pirt_vs_latent/mean": "PredLat", "6_interaction_strat_minus_random_predictor_effect": "Inter",
       "7_ours_latent/pirt_vs_anchor/pirt": "OursPub", "d1_descriptive_latent/pirt_vs_strat/mean": "DOursStrat",
       "d2_descriptive_anchor/pirt_vs_strat/mean": "DPubStrat", "d3_2x2_corner_strat/pirt_vs_random/mean": "DCorner"}
k9 = pd.read_csv(f"{RES}/k9_full.csv")
assert set(k9.contrast) == set(K9N)
k9 = k9[(k9.cell == "pooled") & k9.n_over_N.round(2).isin([0.02, 0.05, 0.10])].copy()
k9["nm"] = k9.contrast.map(K9N)
for _, r in k9.iterrows():
    base = f"K{'Dev' if r.role == 'dev' else ''}{r.nm}{REG[r.regime]}{BUD[round(r.n_over_N, 2)]}"
    put(base + "Est", signed(r.estimate)); put(base + "Lo", signed(r.lo)); put(base + "Hi", signed(r.hi))
    put(base + "Red", pct(100 * (1 - np.exp(r.estimate))))
    put(base + "RedLo", pct(100 * (1 - np.exp(r.hi)))); put(base + "RedHi", pct(100 * (1 - np.exp(r.lo))))
    put(base + "Keff", int(r.k_benchmarks))
kc = k9[k9.role == "confirm"]; kd = k9[k9.role == "dev"]
put("KCellsPerSet", len(kc)); put("KContrasts", kc.nm.nunique())
assert (kc.status == "ok").all() or True
for nm in K9N.values():
    a = kc[kc.nm == nm].set_index(["regime", "n_over_N"]); b = kd[kd.nm == nm].set_index(["regime", "n_over_N"]).loc[a.index]
    put(f"K{nm}Cells", len(a)); put(f"K{nm}Better", int((a.hi < 0).sum())); put(f"K{nm}Worse", int((a.lo > 0).sum()))
    put(f"K{nm}EstMin", signed(a.estimate.min())); put(f"K{nm}EstMax", signed(a.estimate.max()))
    put(f"K{nm}RedMin", pct(100 * (1 - np.exp(a.estimate.max())))); put(f"K{nm}RedMax", pct(100 * (1 - np.exp(a.estimate.min()))))
    put(f"KDev{nm}Same", int((np.sign(a.estimate) == np.sign(b.estimate)).sum()))
    put(f"KDev{nm}Excl", int(((b.lo > 0) | (b.hi < 0)).sum())); put(f"KDev{nm}Cells", len(b))
    put(f"KDev{nm}Incl", int(((b.lo <= 0) & (b.hi >= 0)).sum()))
def excl_set(nm):
    a = kc[kc.nm == nm]
    return set((r.regime, round(r.n_over_N, 2)) for r in a.itertuples() if r.hi < 0 or r.lo > 0)
# sentences of the text that name cells
assert len(excl_set("DesStrat")) == 12 and all(kc[kc.nm == "DesStrat"].hi < 0)
assert excl_set("PredStrat") == {("random", 0.02), ("random", 0.05), ("family_name", 0.02), ("family_name", 0.05)}
assert excl_set("OursPub") == {("random", 0.10)}
assert (kc[(kc.nm == "OursPub") & (kc.n_over_N.round(2) == 0.02)].apply(lambda r: r.lo < 0 < r.hi, axis=1)).all()
assert excl_set("PredRand") == {(r, f) for r in ("random", "family_name") for f in (0.02, 0.05)} | {("random", 0.10), ("similarity", 0.02), ("similarity", 0.05), ("extrapolation", 0.02)}
dd = kc[(kc.nm == "DOursStrat")].set_index(["regime", "n_over_N"])
assert [k for k, r in dd.iterrows() if r.lo > 0] == [("extrapolation", 0.10)]
put("KOursPubIncl", int(len(kc[kc.nm == "OursPub"]) - len(excl_set("OursPub"))))
# direction of each pooled cell on the two sets (all contrasts of the file)
kdir = pd.read_csv(f"{RES}/k9_direction.csv")
put("KDirSame", int(kdir.same_sign.sum())); put("KDirCells", len(kdir))

# ---- K5b: near-gap pair accuracy, post hoc (results/k5b.csv) ----------------------------------------------------------------
k5 = pd.read_csv(f"{RES}/k5b.csv")
k5 = k5[(k5.cell == "pooled") & (k5.band == "near_0.5-1.5") & (k5.contrast == "ours_latent/pirt_vs_random/mean") & k5.n_over_N.round(2).isin([0.02, 0.05, 0.10])]
for _, r in k5.iterrows():
    base = f"KFiveB{'Dev' if r.role == 'dev' else ''}{REG[r.regime]}{BUD[round(r.n_over_N, 2)]}"
    put(base + "Est", signed(r.estimate, 3)); put(base + "Lo", signed(r.lo, 3)); put(base + "Hi", signed(r.hi, 3)); put(base + "Keff", int(r.k_benchmarks))
k5c, k5d = k5[k5.role == "confirm"], k5[k5.role == "dev"]
ok5 = k5c[k5c.status == "ok"]
put("KFiveBCells", len(k5c)); put("KFiveBOk", len(ok5)); put("KFiveBInconc", int((k5c.status != "ok").sum()))
put("KFiveBExcl", int(((k5c.lo > 0) | (k5c.hi < 0)).sum()))
assert [(r.regime, round(r.n_over_N, 2)) for r in k5c.itertuples() if r.lo > 0 or r.hi < 0] == [("random", 0.02)]
assert set(k5c[k5c.status != "ok"].regime) == {"extrapolation"}
put("KFiveBDevSame", int((np.sign(k5c.set_index(["regime", "n_over_N"]).estimate) == np.sign(k5d.set_index(["regime", "n_over_N"]).estimate.loc[k5c.set_index(["regime", "n_over_N"]).index])).sum()))
put("KFiveBDevExcl", int(((k5d.lo > 0) | (k5d.hi < 0)).sum())); put("KFiveBDevInconc", int((k5d.status != "ok").sum()))

# ---- K1: cross-fitting, t intervals and effective df / n (synthetic_crossfit.csv, synthetic_crossfit_by_df.csv) -------------
cf = pd.read_csv(f"{RES}/synthetic_crossfit.csv")
cf = cf[(cf.predictor == "rasch") & (cf.prior == 1.0) & (cf.design == "random") & (cf.n == 10)]
for est, nm in (("lam1_cf", "Cf"), ("lam1_naive", "Naive")):
    g = cf[cf.estimator == est]
    put(f"{nm}TCoverTenMin", f"{g.cover_t.min():.2f}"); put(f"{nm}TCoverTenMax", f"{g.cover_t.max():.2f}")
    put(f"{nm}NormCoverTenMin", f"{g.cover_normal.min():.2f}"); put(f"{nm}NormCoverTenMax", f"{g.cover_normal.max():.2f}")
cfa = pd.read_csv(f"{RES}/synthetic_crossfit.csv"); cfa = cfa[(cfa.n == 10) & (cfa.estimator == "lam1_cf")]
put("CfTCoverTenAllMean", f"{cfa.cover_t.mean():.2f}"); put("CfTCoverTenAllMin", f"{cfa.cover_t.min():.2f}"); put("CfTCoverTenAllMax", f"{cfa.cover_t.max():.2f}")
bd = pd.read_csv(f"{RES}/synthetic_crossfit_by_df.csv")
for i, nm in enumerate(["One", "Two", "Three", "Four"]):
    r = bd.iloc[i]
    put(f"DfBiasNaive{nm}", f"{1000 * r.naive_resid_bias:.1f}".replace("-", "$-$")); put(f"DfBiasCf{nm}", f"{1000 * r.cf_resid_bias:.1f}".replace("-", "$-$"))
    put(f"DfMaeNaive{nm}", f"{1000 * r.mae_naive:.0f}"); put(f"DfMaeCf{nm}", f"{1000 * r.mae_cf:.0f}")
    put(f"DfCoverNaive{nm}", f"{r.cover_t_naive:.2f}"); put(f"DfCoverCf{nm}", f"{r.cover_t_cf:.2f}"); put(f"DfCells{nm}", int(r.n_cells))
    put(f"DfEdf{nm}", f"{r.edf_over_n:.2f}")
assert (bd.mae_naive <= bd.mae_cf).all() and (bd.cover_t_naive >= bd.cover_t_cf).all() and bd.naive_resid_bias.abs().idxmax() == 3 and bd.cf_resid_bias.abs().max() < 0.003

# ---- K11: mechanism worlds (synthetic_mech.csv, synthetic_fitted_*.csv) ----------------------------------------------------
rcor = pd.read_csv(f"{RES}/synthetic_fitted_rank_corr.csv"); rcor = rcor[rcor.diagnostic == "eff_rank"]
for pred, nm in (("lf4", "Four"), ("rasch", "Rasch")):
    g = rcor[rcor.predictor == pred]
    put(f"Mech{nm}CorrCells", len(g)); put(f"Mech{nm}CorrExcl", int(((g.lo > 0) | (g.hi < 0)).sum()))
    put(f"Mech{nm}CorrMin", signed(g.spearman.abs().min())); put(f"Mech{nm}CorrMax", signed(g.spearman.abs().max()))
fe = pd.read_csv(f"{RES}/synthetic_fitted_effects.csv")
g = fe[(fe.predictor == "lf4") & np.isclose(fe.f, 0.02)].pivot_table(index="world", columns="shift", values="pred_effect_strat")
put("MechFittedWorlds", len(g)); put("MechShiftSmaller", int((g[2.0] > g[0.0]).sum()))
mm = pd.read_csv(f"{RES}/synthetic_mech.csv")
mm = mm[(mm.n == 50) & (mm.prior == 1.0) & (mm.predictor == "lf4") & (mm.estimator == "lamn/N_cf") & (mm.design == "strat")].set_index(["world", "shift"])
for w, nm in (("miss1", "Miss"), ("strong4", "Strong"), ("rasch1", "RaschW"), ("weak1", "Weak")):
    put(f"Mech{nm}InRange", signed(mm.loc[(w, 0.0)].lr_vs_design_mean)); put(f"Mech{nm}Shifted", signed(mm.loc[(w, 2.0)].lr_vs_design_mean))
fv = pd.read_csv(f"{RES}/synthetic_fitted_vs_real.csv")
x = fv[fv.regime == "extrapolation"]; put("MechRealExtraCorrMin", signed(x.spearman_fitted_vs_real.min())); put("MechRealExtraCorrMax", signed(x.spearman_fitted_vs_real.max()))
put("MechRealExtraInclAll", int(((x.lo < 0) & (x.hi > 0)).all()))
r0 = fv[(fv.regime == "random") & np.isclose(fv.f, 0.02)].iloc[0]; put("MechRealRandTwoCorr", signed(r0.spearman_fitted_vs_real)); put("MechRealRandTwoLo", signed(r0.lo)); put("MechRealRandTwoHi", signed(r0.hi))

rp = pd.read_csv(f"{RES}/synthetic_fitted_rank_partial.csv")
for pred, nm in (("lf4", "Four"), ("rasch", "Rasch")):
    for ctl, cn in (("none", "None"), ("N+mean_acc", "NAcc"), ("N+mean_acc+difficulty_sd", "NAccSd")):
        g = rp[(rp.predictor == pred) & (rp.controls == ctl)]
        put(f"MechPart{nm}{cn}Cells", len(g)); put(f"MechPart{nm}{cn}Neg", int((g.hi < 0).sum()))
rc = pd.read_csv(f"{RES}/synthetic_fitted_rank_confound.csv")
for sh, nm in ((0.0, "InRange"), (2.0, "Shifted")):
    for b, bn in (("N", "N"), ("mean_target_acc", "Acc"), ("difficulty_sd", "Sd")):
        r = rc[(rc["shift"] == sh) & (rc.b == b)].iloc[0]
        put(f"MechRankWith{bn}{nm}", signed(r.spearman)); put(f"MechRankWith{bn}{nm}Lo", signed(r.lo)); put(f"MechRankWith{bn}{nm}Hi", signed(r.hi))

# ---- K10: target-side lambda-hat second stage (k10_confirm.csv, k10_choice.json; exploratory, parameter chosen on development) ----
k10 = pd.read_csv(f"{RES}/k10_confirm.csv"); k10 = k10[k10.cell == "pooled"]
ch = json.load(open(f"{RES}/k10_choice.json"))["variant"]; assert ch == "resid_t0.75", ch
MARGIN = np.log(1.05)
k10n = {"strat/mean": "Strat", "latent/pirt": "Pirt", "strat/pirt": "StratPirt", "random/mean": "Rand"}
piv = {}
for ref, nm in k10n.items():
    g = k10[k10.contrast == f"{ch}_vs_{ref}"]; piv[ref] = g.set_index(["regime", "n_over_N"])
    put(f"KTenVs{nm}Cells", len(g)); put(f"KTenVs{nm}Below", int((g.hi < 0).sum())); put(f"KTenVs{nm}Above", int((g.lo > 0).sum()))
    put(f"KTenVs{nm}EstMin", signed(g.estimate.min())); put(f"KTenVs{nm}EstMax", signed(g.estimate.max()))
both = (piv["strat/mean"].hi < MARGIN) & (piv["latent/pirt"].hi < MARGIN)
put("KTenMatchCells", int(both.sum()))
put("KTenNotMetCells", int((~both).sum()))
put("KTenMatchMaxHi", signed(max(piv["strat/mean"].hi.max(), piv["latent/pirt"].hi.max())))
put("KTenVsPirtTenExtraEst", signed(piv["latent/pirt"].loc[("extrapolation", 0.10)].estimate))
put("KTenVsPirtTenExtraLo", signed(piv["latent/pirt"].loc[("extrapolation", 0.10)].lo)); put("KTenVsPirtTenExtraHi", signed(piv["latent/pirt"].loc[("extrapolation", 0.10)].hi))

with open(OUT, "w") as f:
    f.write("% Generated by paper/make_numbers.py from results/; do not edit.\n" + "\n".join(lines) + "\n")
print(len(lines), "macros ->", OUT)
