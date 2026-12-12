#!/usr/bin/env python3 -I
"""Writes paper/numbers.tex: every number the text quotes, read from results/ (the delivered result files).

Run from anywhere:  python3 -I paper/tools/gen_numbers.py [--check]
--check regenerates in memory and fails if paper/numbers.tex differs (run after any change of results/).
Macro names are letters only; each is defined next to the statistic it holds (file, filter, aggregation).
"""
import json, sys, math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results"
OUT = ROOT / "paper" / "numbers.tex"
MAIN = ["pima", "acs", "german"]          # the 12 main cells = these datasets x lr, rf, gb, mlp
KS, KSCL, PERM, LIB = "kernel_paired", "kernel_paired_cl", "permutation_antithetic", "kernel_default"
EST = {"ks": KS, "kscl": KSCL, "perm": PERM, "lib": LIB}
CL = {"top": "top1", "set": "topk3", "rbo": "rbo", "sign": "sign", "vec": "rel_l2_le_0.10",
      "order": "rank3exact", "five": "topk5"}

M = {}      # macro name -> (string, definition)


def put(name, value, definition, fmt=None):
    assert name.isalpha(), name
    assert name not in M, name
    if fmt is not None:
        value = fmt.format(value)
    M[name] = (str(value), definition)


def f0(x): return f"{x:,.0f}".replace(",", "\\,")
def f1(x): return f"{x:.1f}"
def f2(x):
    s = f"{x:.2f}"
    return "0.00" if s == "-0.00" else s
def f3(x): return f"{x:.3f}"
def f4(x):
    s = f"{x:.4f}"
    return "0.0000" if s == "-0.0000" else s


def words(n):
    return {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
            9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}[int(n)]


nums = json.load(open(RES / "numbers.json"))
def N(key): return nums[key]["value"]

setting = pd.read_csv(RES / "setting_level.csv")
ops = pd.read_csv(RES / "operating_points_tidy.csv")
model = pd.read_csv(RES / "model_level.csv")


def S(est, claim, tau=0.9, iset="population", estimand="vs_reference", default=True):
    x = setting[(setting.estimator == est) & (setting.claim == claim) & (setting.tau == tau)
                & (setting.instance_set == iset) & (setting.estimand == estimand) & (setting.dataset.isin(MAIN))]
    return x[x.is_default == True] if default else x


def O(est, claim, tau=0.9, iset="population"):
    return ops[(ops.estimator == est) & (ops.claim == claim) & (ops.tau == tau) & (ops.instance_set == iset)
               & (ops.estimand == "vs_reference") & (ops.dataset.isin(MAIN))]


# ---------------------------------------------------------------- 5.1 verdicts at the library-default budget
for ek, est in EST.items():
    for ck, claim in CL.items():
        x = S(est, claim)
        if len(x) == 0:
            continue
        n = len(x)
        a = int((x.verdict == "adequate").sum())
        sub = int((x.verdict == "adequate_on_average_not_on_subset").sum())
        na = int((x.verdict == "not_adequate").sum())
        base = f"{ek}{ck}"
        put(f"nAd{base}", a, f"setting_level.csv: {est}, claim {claim}, tau 0.9, population, vs_reference, default budget (j=0): cells with verdict adequate")
        put(f"nSub{base}", sub, f"same: cells with verdict adequate_on_average_not_on_subset")
        put(f"nNot{base}", na, f"same: cells with verdict not_adequate")
        put(f"nCells{base}", n, f"same: number of cells in the selection")
        put(f"w{base}", words(a), "number of adequate cells, in words")

put("nAdPrimaryMinks", min(int(M[f"nAdks{c}"][0]) for c in ["top", "set", "rbo", "sign", "vec"]), "smallest over the five primary claims of the number of cells adequate at the default budget (KS, tau 0.9)")

# escalation against the exact matched-total uniform comparator (fine grid), LODO, fresh 4x rule
ESCK = lambda est, sc, st: N(f"cert.escalation.LODO.{est}.{sc}.fine.{st}")
put("escKsGain", f3(max(ESCK("ks", sc, "max_diff") for sc in ["certificate_raw_z", "certificate_log1p_z", "gaussian_z"])), "numbers.json cert.escalation.LODO.ks.<scorer>.fine.max_diff: largest over the planned certificate, the post hoc certificate and the Gaussian z of the largest gain of escalation over exact matched-total uniform allocation (reliability of top-1, absolute)")
put("escKsLoss", f2(-min(ESCK("ks", sc, "min_diff") for sc in ["certificate_raw_z", "certificate_log1p_z", "gaussian_z"])), "numbers.json cert.escalation.LODO.ks.<scorer>.fine.min_diff: largest over the same three scorers of the largest loss (absolute reliability, shown as a positive number)")
put("escKsclGain", f3(max(ESCK("ks_cl", sc, "max_diff") for sc in ["certificate_raw_z", "certificate_log1p_z", "gaussian_z"])), "numbers.json cert.escalation.LODO.ks_cl.<scorer>.fine.max_diff: as escKsGain for KS-CL")
put("escPermGain", f3(max(ESCK("perm", sc, "max_diff") for sc in ["certificate_raw_z", "certificate_log1p_z", "gaussian_z"])), "numbers.json cert.escalation.LODO.perm.<scorer>.fine.max_diff: as escKsGain for Perm")

# tau sensitivity of the verdict at default (ks, population): adequate counts at 0.8 and 0.95
for tau, tk in [(0.8, "eighty"), (0.95, "ninetyfive")]:
    for ck, claim in CL.items():
        x = S(KS, claim, tau=tau)
        if len(x):
            put(f"nAdTau{tk}ks{ck}", int((x.verdict == "adequate").sum()), f"as nAd, tau {tau}")
            put(f"nCellsTau{tk}ks{ck}", len(x), "cells in the selection")
# margin-stratified instances at default
for ck, claim in CL.items():
    x = S(KS, claim, iset="margin_strat")
    if len(x):
        put(f"nAdMarginks{ck}", int((x.verdict == "adequate").sum()), "as nAd, margin-stratified instances, tau 0.9")
        put(f"nSubMarginks{ck}", int((x.verdict == "adequate_on_average_not_on_subset").sum()), "as nSub, margin-stratified")
        put(f"nCellsMarginks{ck}", len(x), "cells")

# ---------------------------------------------------------------- 5.2 operating points
for ek, est in EST.items():
    for ck, claim in CL.items():
        x = O(est, claim)
        if len(x) == 0:
            continue
        r = x.op_ii_budget
        dflt = 2 * x.d + 2048
        base = f"{ek}{ck}"
        put(f"opMed{base}", f0(r.median()) if r.notna().any() else "--", f"operating_points_tidy.csv: median over the cells that reached it of the smallest grid budget with condition (ii), {est}, {claim}, tau 0.9, population")
        put(f"opMin{base}", f0(r.min()) if r.notna().any() else "--", "minimum over cells")
        put(f"opMax{base}", f0(r.max()) if r.notna().any() else "--", "maximum over cells")
        put(f"opReached{base}", int(r.notna().sum()), "cells that reach condition (ii) within the grid")
        put(f"opCells{base}", len(x), "cells in the selection")
        put(f"opLeDefault{base}", int((r <= dflt).sum()), "cells whose operating point is at most the library default 2d+2048")
        put(f"opMaxXDefault{base}", f"{(r / dflt).max():.2g}" if r.notna().any() else "--", "largest operating point over the default over the cells")
        put(f"opMinXDefault{base}", f"{(r / dflt).min():.2g}" if r.notna().any() else "--", "smallest operating point over the default")
        put(f"opGeTwoD{base}", int((r >= 2.0 ** x.d).sum()), "cells whose operating point is at least 2^d (enumeration is cheaper)")
        put(f"opFloor{base}", int((r == 32).sum()), "cells whose operating point is the first grid budget (32): the true value is at or below it")

# two-run reading and estimator comparison ratios are added below
e1b = N  # alias for readability
for ck, claim in [("top", "top1"), ("set", "topk3"), ("rbo", "rbo"), ("sign", "sign"), ("vec", "rel_l2_le_0.10")]:
    put(f"eLogKsPerm{ck}", f1(N(f"e1b.kernel_paired_vs_permutation_antithetic.{claim}.median_log2_ratio")), "numbers.json e1b: median over cells of log2(op_ks/op_perm); negative: ks needs fewer evaluations")
    if f"e1b.kernel_paired_vs_kernel_paired_cl.{claim}.median_log2_ratio" not in nums:
        continue   # ks_cl never reaches the top-3 set: no ratio
    put(f"eLogKsKscl{ck}", f1(-N(f"e1b.kernel_paired_vs_kernel_paired_cl.{claim}.median_log2_ratio")), "numbers.json e1b: median over cells (neither censored) of log2(op_kscl/op_ks)")
    put(f"eCellsKsKscl{ck}", N(f"e1b.kernel_paired_vs_kernel_paired_cl.{claim}.cells"), "cells in that median")
put("eLogKsLibtop", f1(N("e1b.kernel_default_vs_kernel_paired.top1.median_log2_ratio")), "median log2(op_lib/op_ks)")

# library check
for ds in MAIN:
    put(f"libPass{ds}", N(f"libcheck.{ds}.pass"), "numbers.json libcheck: rows (model, claim in top1/top3set/sign, j in -1,0,1) with |mean ks - mean lib| <= 0.05 and the same tau=0.9 label")
    put(f"libTotal{ds}", N(f"libcheck.{ds}.total"), "rows checked")

# ---------------------------------------------------------------- every scalar of numbers.json, under a mechanical name
# name = "J" + the dotted key in CamelCase, digits spelled out ("h2.kernel_paired.top1.spearman" -> \\JHTwoKernelPairedTopOneSpearman);
# each value is formatted once (counts as integers, |x| < 0.01 in powers of ten, else two decimals); the definition is the key and its account.
DIG = "Zero One Two Three Four Five Six Seven Eight Nine".split()


def mech(key):
    out = []
    for tok in key.replace(".", "_").split("_"):
        if tok == "":
            out.append("Pt")
            continue
        w = ""
        for ch in tok:
            w += DIG[int(ch)] if ch.isdigit() else ch
        out.append(w[:1].upper() + w[1:])
    return "J" + "".join(out)


def fnum(x):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, int):
        return f0(x) if abs(x) >= 10000 else str(x)
    if x == 0:
        return "0"
    if abs(x) < 0.01:
        m, e = f"{x:.1e}".split("e")
        return f"${m}\\times10^{{{int(e)}}}$"
    if abs(x) >= 100:
        return f0(x)
    return f2(x)


def short(a):
    a = str(a).replace("\n", " ")
    return a[:160]


def scalars(key, v, acc):
    if isinstance(v, dict) and "value" in v:
        acc = v.get("account", acc)
        v = v["value"]
    elif isinstance(v, dict):
        for k2, v2 in v.items():
            yield from scalars(f"{key}.{k2}", v2, acc)
        return
    yield key, v, acc


for k0, v0 in nums.items():
    for key, v, acc in scalars(k0, v0, ""):
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v)):
            put(mech(key), fnum(v), f"numbers.json {key}: {short(acc)}")
        elif isinstance(v, bool):
            put(mech(key), fnum(v), f"numbers.json {key}")
        elif isinstance(v, list) and len(v) == 2 and all(isinstance(t, (int, float)) for t in v):
            put(mech(key) + "Lo", fnum(v[0]), f"numbers.json {key}[0]: {short(acc)}")
            put(mech(key) + "Hi", fnum(v[1]), f"numbers.json {key}[1]: {short(acc)}")

# certificate: paired AUC differences (cert_auc_ece.csv, LODO), range over the held-out datasets of each evaluation range
ce = pd.read_csv(RES / "cert_auc_ece.csv")
for sch, schk in [("LODO", ""), ("LOMO", "Lomo"), ("within_dataset_2fold", "Wd")]:
  for rk, rv in [("pooled_all", "All"), ("pooled_restricted_base_0.1_0.9", "Res")]:
    for ek, est in [("ks", "ks"), ("kscl", "ks_cl"), ("perm", "perm")]:
        x = ce[(ce.estimator == est) & (ce.scheme == sch) & (ce.range == rk)]
        for sc, sk in [("gaussian_z", "Gauss"), ("budget_only", "Budget"), ("margin_only", "Margin"), ("certificate_raw_z", "Raw")]:
            y = x[x.scorer == sc]
            for var, vk in [("log1p", "Log"), ("raw", "Raw")]:
                if sc == "certificate_raw_z" and var == "raw":
                    continue
                col = f"dauc_certificate_{var}_z_minus_scorer"
                if len(y):
                    d0 = f"cert_auc_ece.csv {sch} {rk}, {est}: AUC(certificate_{var}_z) - AUC({sc}), paired over runs"
                    put(f"cD{schk}{rv}{vk}{sk}{ek}Min", f4(y[col].min()), d0 + "; smallest over the held-out datasets")
                    put(f"cD{schk}{rv}{vk}{sk}{ek}Max", f4(y[col].max()), "largest over the held-out datasets")
                    put(f"cD{schk}{rv}{vk}{sk}{ek}LoMin", f4(y[col.replace("minus_scorer", "lo")].min()), "smallest lower bootstrap bound over held-out datasets")
                    put(f"cD{schk}{rv}{vk}{sk}{ek}HiMax", f4(y[col.replace("minus_scorer", "hi")].max()), "largest upper bootstrap bound")

# certificate: pooled AUC of KS on German, held out (the one KS dataset where the baselines rank above the Gaussian z)
xg = ce[(ce.estimator == "ks") & (ce.scheme == "LODO") & (ce.range == "pooled_all") & (ce.heldout == "german")].set_index("scorer")
for sc, sk in [("gaussian_z", "Gauss"), ("budget_only", "Budget"), ("margin_only", "Margin"), ("certificate_raw_z", "Raw")]:
    put(f"cGerks{sk}Auc", f3(xg.loc[sc, "auc"]), f"cert_auc_ece.csv LODO pooled_all, ks, held-out german, scorer {sc}: auc")

# certificate: within-budget AUC (median over the budgets of the AUC computed at one budget), range over the held-out datasets
NJ = json.load(open(RES / "numbers.json"))
for ek, est in [("ks", "ks"), ("kscl", "ks_cl"), ("perm", "perm")]:
    for sc, sk in [("gaussian_z", "Gauss"), ("margin_only", "Margin"), ("certificate_raw_z", "Raw"), ("certificate_log1p_z", "Log")]:
        v = [NJ[f"cert.{est}.LODO.{h}.within_budget.{sc}.auc_median"]["value"] for h in ["acs", "german", "pima"]]
        put(f"cWithin{sk}{ek}Min", f2(min(v)), f"numbers.json cert.{est}.LODO.<held-out>.within_budget.{sc}.auc_median: median over the budgets of the within-budget AUC; smallest over the three held-out datasets")
        put(f"cWithin{sk}{ek}Max", f2(max(v)), "largest over the three held-out datasets")

# ---------------------------------------------------------------- cells that fail at the default budget, named
NAME = {"pima": "Pima", "acs": "ACS", "german": "German", "lr": "LR", "rf": "RF", "gb": "GB", "mlp": "MLP"}


def cells_where(est, claim, verdicts, tau=0.9, iset="population"):
    x = S(est, claim, tau=tau, iset=iset)
    x = x[x.verdict.isin(verdicts)].sort_values(["dataset", "model"])
    return [f"{NAME[a]} {NAME[b]}" for a, b in zip(x.dataset, x.model)]


def listing(items):
    if not items:
        return "none"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


for ck in ["order", "five", "set"]:
    for ek in ["ks"]:
        c = CL[ck]
        put(f"cellsSub{ek}{ck}", listing(cells_where(EST[ek], c, ["adequate_on_average_not_on_subset"])), f"setting_level.csv: cells with verdict adequate_on_average_not_on_subset, {EST[ek]}, {c}, tau 0.9, default budget")
        put(f"cellsNot{ek}{ck}", listing(cells_where(EST[ek], c, ["not_adequate"])), "cells with verdict not_adequate, same selection")
for ck in ["set"]:
    x = S(KS, CL[ck], tau=0.95)
    put(f"nSubTauninetyfiveksset", int((x.verdict == "adequate_on_average_not_on_subset").sum()), "cells adequate on average, not on a subset, at tau 0.95")
    put(f"nNotTauninetyfiveksset", int((x.verdict == "not_adequate").sum()), "cells not adequate at tau 0.95")

# ---------------------------------------------------------------- the d axis within German (daxis.csv): series = one model across d = 10, 14, 17, 20
dax = pd.read_csv(RES / "daxis.csv")
for ek, est in [("ks", KS), ("perm", PERM)]:
    for ck, claim in CL.items():
        y = dax[(dax.estimator == est) & (dax.claim == claim)].groupby("model").op_nondecreasing_in_d.first().dropna()
        if len(y):
            put(f"dxUp{ek}{ck}", int(y.sum()), f"daxis.csv: {est}, {claim}: models (series over d = 10, 14, 17, 20) whose operating point is non-decreasing in d")
            put(f"dxN{ek}{ck}", len(y), "series with a defined operating point at all four d")

# ---------------------------------------------------------------- validity.json
val = json.load(open(RES / "validity.json"))
bud = val["additive_control_budgets"]
for ek in ["ks", "ks_cl", "perm"]:
    r = val[f"additive_control_pima_lr_logodds_relL2_{ek}"]
    k2 = ek.replace("_", "")
    put(f"vAddMax{k2}", fnum(max(r)), f"validity.json additive_control_pima_lr_logodds_relL2_{ek}: largest over the {len(r)} budgets of the mean relative L2 error against the exact value (additive LR on Pima)")
    for j in [0, 5, 10]:
        put(f"vAdd{k2}M{mech(str(bud[j]))[1:]}", fnum(r[j]), f"same, at budget {bud[j]}")
cov = [c for k in val if k.endswith("coverage95") and not k.startswith("synth_additive_perm") for c in val[k]]
put("vCovMin", f2(min(cov)), "validity.json synth_*_coverage95: smallest coverage of the nominal 95% in-run interval over KS-CL (additive, interaction) and Perm (interaction) games and three budgets (Perm on the additive game has a zero standard error and is excluded)")
put("vCovMax", f2(max(cov)), "largest, same set")
tre = json.load(open(RES / "validity_trees.json"))
rel = [v2["rel_to_scale"] for ds, d1 in tre.items() for m, v2 in d1.items() if not (ds == "pima" and m == "rf")]
put("vTreeMaxRel", fnum(max(rel)), "validity_trees.json: largest relative difference between exact phi* and interventional TreeSHAP over all datasets and tree models except Pima RF")
put("vTreePimaRfRel", fnum(tre["pima"]["rf"]["rel_to_scale"]), "validity_trees.json pima rf: max abs difference / max |phi*|")
put("vTreePimaRfAbs", fnum(tre["pima"]["rf"]["max_abs_diff"]), "validity_trees.json pima rf: max abs difference")

# ---------------------------------------------------------------- German Credit alone (d=20: the only dataset where the library default samples)
for ek, est in EST.items():
    for ck, claim in CL.items():
        x = S(est, claim)
        x = x[x.dataset == "german"]
        if len(x):
            put(f"gAd{ek}{ck}", int((x.verdict == "adequate").sum()), f"setting_level.csv: German, {est}, {claim}, tau 0.9, population, default budget: models (of {len(x)}) with verdict adequate")
            put(f"gN{ek}{ck}", len(x), "models")
        o = O(est, claim)
        o = o[o.dataset == "german"]
        if len(o) and o.op_ii_budget.notna().any():
            put(f"gOpMin{ek}{ck}", f0(o.op_ii_budget.min()), "operating_points_tidy.csv: German, smallest over the four models")
            put(f"gOpMax{ek}{ck}", f0(o.op_ii_budget.max()), "operating_points_tidy.csv: German, largest over the four models")
            put(f"gOpMaxX{ek}{ck}", f"{(o.op_ii_budget / (2 * o.d + 2048)).max():.2g}", "largest operating point over the default budget (2d+2048), German")

# ---------------------------------------------------------------- E3: budget rule predicted from sigma at the pilot budget m0 (e3_prediction.csv)
e3 = pd.read_csv(RES / "e3_prediction.csv")
e3 = e3[(e3.tau == 0.9) & e3.op_measured_reached & e3.op_predicted_reached & ~e3.op_measured_at_or_below_m0]
SRC = {"oracle": "Pilot", "inrun_split": "Split", "inrun": "Inrun"}
for ek, est in [("ks", KS), ("kscl", KSCL), ("perm", PERM)]:
    for sk, sv in SRC.items():
        for ck, claim in [("top", "top1"), ("set", "topk3"), ("sign", "sign")]:
            y = e3[(e3.estimator == est) & (e3.sigma_source == sk) & (e3.claim == claim)]
            if len(y):
                put(f"eThree{sv}{ek}{ck}N", len(y), f"e3_prediction.csv: {est}, sigma source {sk}, {claim}, tau 0.9: (cell) rows where the measured operating point is reached, above the pilot budget m0, and predicted")
                put(f"eThree{sv}{ek}{ck}In", int((y.log2_error.abs() <= 1).sum()), "of those rows, predicted within one doubling of the measured operating point")
                put(f"eThree{sv}{ek}{ck}Med", f1(y.log2_error.median()), "median of log2(predicted / measured operating point) over those rows")

# ---------------------------------------------------------------- H1: oracle plug-in against the measurement noise floor (h1_plugin.csv)
h1 = pd.read_csv(RES / "h1_plugin.csv")
for ek, code in [("ks", "ks"), ("kscl", "ks_cl"), ("perm", "perm")]:
    g = h1[h1.estimator_code == code]
    put(f"hOneRows{ek}", len(g), f"h1_plugin.csv: rows (dataset, model, budget) of {code}")
    put(f"hOneMae{ek}", f3(g.mae_mv.median()), "median over rows of the mean absolute error of the multivariate plug-in against measured per-instance top-1 reliability")
    put(f"hOneFloor{ek}", f3(g.noise_floor_mv.median()), "median over rows of the error the plug-in would have if it were exact (the sampling noise of reliability from 100 repeats)")
    put(f"hOneExcessMax{ek}", f3(g.mae_mv_minus_floor.max()), "largest excess of the error over that floor")
    put(f"hOneFail{ek}", int((~g.holds_mv).sum()), "rows where the error exceeds 0.05")
    put(f"hOneFailMin{ek}", int(((~g.holds_mv) & (g.budget == g.budget.min())).sum()), "of those, rows at the smallest budget (32)")
    put(f"hOnePwFail{ek}", int((~g.holds_pw).sum()), "rows where the pairwise plug-in's error exceeds 0.05")

# ---------------------------------------------------------------- certificate: AUC, ECE and base rate per held-out dataset (cert_auc_ece.csv, LODO), as min--max over held-out datasets
SC = {"gaussian_z": "Gauss", "budget_only": "Budget", "margin_only": "Margin", "certificate_raw_z": "Raw",
      "certificate_log1p_z": "Log", "always_trust": "Trust"}
RNG = {"pooled_all": "All", "pooled_restricted_base_0.1_0.9": "Res"}
for ek, est in [("ks", "ks"), ("kscl", "ks_cl"), ("perm", "perm")]:
    for rk, rv in RNG.items():
        x = ce[(ce.estimator == est) & (ce.scheme == "LODO") & (ce.range == rk)]
        if x.empty:
            continue
        put(f"cHeld{rv}{ek}", ", ".join(sorted(NAME[h] for h in x.heldout.unique())), f"cert_auc_ece.csv LODO {rk}, {est}: held-out datasets with a score in this range")
        for sc, sv in SC.items():
            y = x[x.scorer == sc]
            if y.empty:
                continue
            for stat in ["auc", "ece", "base_rate"]:
                st = {"auc": "Auc", "ece": "Ece", "base_rate": "Base"}[stat]
                put(f"c{rv}{sv}{ek}{st}Min", f2(y[stat].min()), f"cert_auc_ece.csv LODO {rk}, {est}, scorer {sc}: smallest {stat} over the held-out datasets of that range")
                put(f"c{rv}{sv}{ek}{st}Max", f2(y[stat].max()), "largest over the held-out datasets of that range")

# certificate vs Gaussian z: held-out datasets (restricted range, LODO) where the certificate's ECE is lower
for ek, est in [("ks", "ks"), ("kscl", "ks_cl")]:
    x = ce[(ce.estimator == est) & (ce.scheme == "LODO") & (ce.range == "pooled_restricted_base_0.1_0.9")]
    for sc, sk in [("certificate_raw_z", "Raw"), ("certificate_log1p_z", "Log")]:
        a = x[x.scorer == sc].set_index("heldout").ece
        b = x[x.scorer == "gaussian_z"].set_index("heldout").ece
        put(f"cEceLower{sk}{ek}", int((a < b).sum()), f"cert_auc_ece.csv LODO restricted range, {est}: held-out datasets where ECE({sc}) < ECE(gaussian_z)")
        put(f"cEceOf{sk}{ek}", len(a), "held-out datasets with a restricted range")


# E7: explainer variance against refit variance at the default budget
e7 = pd.read_csv(RES / "e7_context_ratio.csv")
e7 = e7[e7.is_default]
for ek, est in [("ks", "ks"), ("kscl", "ks_cl"), ("perm", "perm")]:
    g = e7[e7.estimator == est]
    d0 = f"e7_context_ratio.csv, {est}, default budget, 12 cells: "
    put(f"eSevenMin{ek}", fnum(g.ratio.min()), d0 + "smallest ratio of explainer variance to refit variance (ratio of means over the first 50 instances)")
    put(f"eSevenMax{ek}", fnum(g.ratio.max()), d0 + "largest ratio")
    put(f"eSevenMed{ek}", fnum(g.ratio.median()), d0 + "median ratio")
    put(f"eSevenRevMax{ek}", f0(100 * g.share_reversed.max()), d0 + "largest share (percent) of instances whose explainer variance exceeds the refit variance")
    put(f"eSevenRevCells{ek}", int((g.share_reversed > 0.25).sum()), d0 + "cells where more than a quarter of the instances have explainer variance above refit variance")
put("eSevenRefits", int(e7.n_refits.iloc[0]), "bootstrap refits per cell")
put("eSevenInst", int(e7.n_instances.iloc[0]), "instances per cell in E7")
put("eSevenAucSdMax", f3(e7.refit_test_auc_sd.max()), "largest sd over the 5 refits of the test AUC in a cell")


def write(path):
    lines = ["% generated by paper/tools/gen_numbers.py from results/ -- do not edit",
             "% each macro: value  %  definition"]
    for k in sorted(M):
        v, d = M[k]
        lines.append(f"\\providecommand{{\\{k}}}{{{v}}} % {d}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = write(OUT)
    if "--check" in sys.argv:
        old = OUT.read_text() if OUT.exists() else ""
        if old != text:
            sys.exit("numbers.tex is stale: run paper/tools/gen_numbers.py")
        print("numbers.tex up to date,", len(M), "macros")
    else:
        OUT.write_text(text)
        print("wrote", OUT, len(M), "macros")
