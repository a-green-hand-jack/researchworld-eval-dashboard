"""Generate paper/gen/numbers.tex (macros \\N{key}) and LaTeX tables from results/derived. No number is typed by hand.
Usage: python code/make_tex.py"""
import os, sys, json, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *

OUT = os.path.join(RES, "derived")
GEN = "/work/paper/gen"
os.makedirs(GEN, exist_ok=True)
cells = pd.read_csv(os.path.join(OUT, "cells.csv"))
extra = pd.read_csv(os.path.join(OUT, "extra.csv"))
cstar = pd.read_csv(os.path.join(OUT, "cstar.csv"))
HYP = json.load(open(os.path.join(OUT, "hyp.json")))
NUM = {}
NAME = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}
DSN = {"german": "German", "pima": "Pima", "gmsc": "GMSC", "acs_income": "ACS-Inc", "acs_pubcov": "ACS-Pub", "arrhythmia": "Arrhy."}


def f2(x): return f"{x:.2f}"
def f3(x): return f"{x:.3f}"
def f1(x): return f"{x:.1f}"
def pc(x, n=0): return f"{100 * x:.{n}f}\\%"
def rng(lo, hi, f=f2):
    a, b = f(lo), f(hi)
    return a if a == b else f"{a}--{b}"
def put(k, v): NUM[k] = str(v)


def cl(exp, ds, kind, c=0, ms=0, mode="fixed", B=100):
    q = cells[(cells.exp == exp) & (cells.ds == ds) & (cells.model == kind) & (cells.c == c) & (cells.ms == ms)
              & (cells["mode"] == mode) & (cells.B == B)]
    return q.iloc[0] if len(q) else None


# ------------------------------------------------------------------ setup
put("nDatasets", len(DATASETS)); put("nModels", len(MODELS))
main = cells[cells.ms == 0]
put("nCells", len(cells))
put("nRuns", f"{int((cells.N * cells.R).sum()):,}".replace(",", "{,}"))
put("rowsG", f1((cells.rows_mean * cells.N * cells.R).sum() / 1e9))
refsecs = sum(float(np.load(f)["secs"]) for f in glob.glob(os.path.join(RES, "runs", "ref", "*.npz")))
tot = (cells.secs_mean * cells.N * cells.R).sum()
put("cpuHoursExplain", f1(tot / 3600)); put("cpuHoursRef", f1(refsecs / 3600))
infos = {ds: json.load(open(os.path.join(RES, "artifacts", ds, "info.json"))) for ds in DATASETS}
auc = [v["auc"] for ds in DATASETS for k, v in infos[ds]["models"].items() if k.endswith("s0")]
put("aucMin", f2(min(auc))); put("aucMax", f2(max(auc)))
put("lrGmscAuc", f2(infos["gmsc"]["models"]["lr_s0"]["auc"])); put("mlpArrAuc", f2(infos["arrhythmia"]["models"]["mlp_s0"]["auc"]))

# ------------------------------------------------------------------ H1 / default
ka = cells[cells.exp == "kauto"]
big = ka[ka.d > 10]; small = ka[ka.d <= 10]
put("nDefault", len(ka)); put("nDefaultDet", int((small.verdict == "deterministic").sum())); put("nDefaultSmall", len(small))
put("nDefaultBig", len(big)); put("nDefaultBigAdeq", int((big.verdict == "adequate").sum()))
put("nDefaultBigInadeq", int((big.verdict == "inadequate").sum()))
mid = big[big.ds != "arrhythmia"]
put("defMidLo", f2(mid.O3.min())); put("defMidHi", f2(mid.O3.max())); put("defMidLoCI", f2(mid.O3_lo.min()))
arr = big[big.ds == "arrhythmia"]
put("defArrLo", f2(arr.O3.min())); put("defArrHi", f2(arr.O3.max()))
put("defArrUnrelLo", pc(arr.frac_unrel.min())); put("defArrUnrelHi", pc(arr.frac_unrel.max()))
put("defArrAccLo", f2(arr.accO3.min())); put("defArrAccHi", f2(arr.accO3.max()))
put("defArrRelErrLo", f2(arr.relerr.min())); put("defArrRelErrHi", f2(arr.relerr.max()))
put("defMidAccLo", f2(mid.accO3.min())); put("defMidAccHi", f2(mid.accO3.max()))
put("defMidRelErrLo", f2(mid.relerr.min())); put("defMidRelErrHi", f2(mid.relerr.max()))
nl = cells[cells.exp == "kauto_nol1"]
put("nDefMidCells", len(mid))
refse = cells[(cells.exp == "kern") & (cells.ref_kind == "perm-100")].ref_se_rel
put("refSEmin", pc(refse.min(), 1)); put("refSEmax", pc(refse.max(), 1))
vals = []
for ds in DATASETS:
    r = load_ref(ds, "rf")
    if r is not None:
        vals.append(np.mean(np.linalg.norm(r["perm"] - r["tree"], axis=1) / np.linalg.norm(r["tree"], axis=1)))
put("refPermVsExactLo", pc(min(vals), 1)); put("refPermVsExactHi", pc(max(vals), 1))
dd = []
for ds in ["pima", "gmsc", "acs_income"]:
    r = load_ref(ds, "rf")
    dd.append(np.abs(r["exact"] - r["tree"]).max())
put("refTreeVsEnumMax", f"{max(dd):.1e}")
put("nolMidLo", f2(nl[nl.ds != "arrhythmia"].O3.min())); put("nolMidHi", f2(nl[nl.ds != "arrhythmia"].O3.max()))
put("nolArrRange", rng(nl[nl.ds == "arrhythmia"].O3.min(), nl[nl.ds == "arrhythmia"].O3.max()))
put("nolMidRelErrLo", f3(nl[nl.ds != "arrhythmia"].relerr.min())); put("nolMidRelErrHi", f3(nl[nl.ds != "arrhythmia"].relerr.max()))
put("nolArrRelErrLo", f2(nl[nl.ds == "arrhythmia"].relerr.min())); put("nolArrRelErrHi", f2(nl[nl.ds == "arrhythmia"].relerr.max()))
put("nolArrVerdicts", ", ".join(sorted(set(nl[nl.ds == "arrhythmia"].verdict))))
e2 = pd.read_csv(os.path.join(OUT, "e2_l1.csv"))
put("e2DiffLo", f2(e2["diff"].min())); put("e2DiffHi", f2(e2["diff"].max()))
put("e2AccDiffLo", f2(e2.acc_diff.min())); put("e2AccDiffHi", f2(e2.acc_diff.max()))
put("e2NNonzero", f1(e2.n_nonzero_nol1[e2.ds == "arrhythmia"].iloc[0]))
put("e2nSigWorseO3", int((e2.hi < 0).sum())); put("e2n", len(e2)); put("e2AccDropMax", f2(-e2.acc_diff.min())); put("e2AccDropMin", f2(-e2.acc_diff.max()))
put("e2nSigWorseAcc", int((e2.acc_hi < 0).sum()))
for T, nm in [(0.8, "80"), (0.95, "95")]:
    put(f"defBig{nm}Adeq", int((big[f"verdict{nm}"] == "adequate").sum()))

# ------------------------------------------------------------------ sweep summary / c*
sw = cells[cells.exp.isin(["kern", "perm"])]
k1 = cells[(cells.exp == "kern") & (cells.c == 1)]
put("nKernC1Blow", int((k1.frac_blowup > 0).sum())); put("kernC1BlowFracLo", pc(k1[k1.frac_blowup > 0].frac_blowup.min(), 1)); put("kernC1BlowFracHi", pc(k1.frac_blowup.max(), 1)); put("nKernC1", len(k1))
_m, _e = f"{k1.D.max():.0e}".split("e+")
put("kernC1BlowMaxRMS", f"${_m}\\times10^{{{int(_e)}}}$")
c4 = sw[(sw.c == 4) & (sw.ds != "arrhythmia")]
put("O3atC4Lo", f2(c4.O3.min())); put("O3atC4Med", f2(c4.O3.median()))
c8 = sw[(sw.c == 8) & (sw.ds != "arrhythmia")]
put("O3atC8Lo", f2(c8.O3.min())); put("O3atC8Med", f2(c8.O3.median()))
c2 = sw[(sw.c == 2) & (sw.ds != "arrhythmia")]
put("O3atC2Lo", f2(c2.O3.min())); put("O3atC2Med", f2(c2.O3.median()))
c64 = sw[(sw.c == 64) & (sw.ds != "arrhythmia") & (~sw.exhaustive)]
put("O3atC64Lo", f2(c64.O3.min())); put("O3atC64Hi", f2(c64.O3.max()))
for e, nm in [("kern", "K"), ("perm", "P")]:
    g = cstar[(cstar.exp == e)]
    ok = g[g.ds != "arrhythmia"]
    put(f"cstar90Med{nm}", int(ok.cstar90.median())); put(f"cstar90Max{nm}", int(ok.cstar90.max()))
    put(f"Mstar90Lo{nm}", int(ok.M_cstar90.min())); put(f"Mstar90Hi{nm}", int(ok.M_cstar90.max()))
    put(f"Mstar90Med{nm}", int(ok.M_cstar90.median()))
    put(f"cstar95Max{nm}", int(ok.cstar95.max()) if ok.cstar95.notna().all() else "NA")
    ar = g[g.ds == "arrhythmia"]
    put(f"arrNever90{nm}", int(ar.cstar90.isna().sum()))
    put(f"nNever95{nm}", int(g.cstar95.isna().sum())); put(f"nNever90{nm}", int(g.cstar90.isna().sum()))
for e, nm in [("kern", "K"), ("perm", "P")]:
    for k in MODELS:
        g = cstar[(cstar.exp == e) & (cstar.model == k) & (cstar.ds != "arrhythmia")]
        put(f"MstarMed{k.upper()}{nm}", int(g.M_cstar90.median()))
_ar = cstar[(cstar.ds == "arrhythmia") & (cstar.exp.isin(["kern", "perm"]))].M_cstar90.dropna()
put("arrMstarLo", int(_ar.min())); put("arrMstarHi", int(_ar.max()))
_lv = cstar[(cstar.exp == "lev") & (cstar.ds != "arrhythmia")]
put("MstarLoLev", int(_lv.M_cstar90.min())); put("MstarHiLev", int(_lv.M_cstar90.max())); put("MstarMedLev", int(_lv.M_cstar90.median()))
put("levNever90Arr", int(cstar[(cstar.exp == "lev") & (cstar.ds == "arrhythmia")].cstar90.isna().sum()))
# attribution concentration: share of sum|phi*| held by the top-3 attributes (reference vectors)
_conc = {}
for ds in DATASETS:
    v = []
    for k in MODELS:
        r = load_ref(ds, k); a = np.sort(np.abs(r["ref"]), axis=1)[:, ::-1]
        v.append((a[:, :3].sum(1) / a.sum(1)).mean())
    _conc[ds] = v
put("concArrLo", pc(min(_conc["arrhythmia"]))); put("concArrHi", pc(max(_conc["arrhythmia"])))
put("concOthLo", pc(min(min(v) for k, v in _conc.items() if k != "arrhythmia"))); put("concOthHi", pc(max(max(v) for k, v in _conc.items() if k != "arrhythmia")))
# ordered top-3 adequacy
ex2 = extra[extra.exp.isin(["kern", "perm", "lev"])].copy()
rows = []
for (e, ds, kind), g in ex2.groupby(["exp", "ds", "model"]):
    g = g.sort_values("c"); ok = ((g.ordered3_lo >= 0.9) | g.exhaustive).values
    # exclude blown-up kernel c=1
    cs = None
    for i in range(len(g)):
        if ok[i:].all():
            cs = int(g.c.iloc[i]); break
    d = D_OF[ds]
    rows.append(dict(exp=e, ds=ds, model=kind, cstar_ord=cs, M_ord=None if cs is None else cs * (2 * d + 1)))
cso = pd.DataFrame(rows); cso.to_csv(os.path.join(OUT, "cstar_ordered.csv"), index=False)
for e, nm in [("kern", "K"), ("perm", "P")]:
    g = cso[(cso.exp == e) & (cso.ds != "arrhythmia")]
    put(f"ordNever{nm}", int(g.cstar_ord.isna().sum())); put(f"ordMedC{nm}", int(g.cstar_ord.dropna().median()))
    put(f"ordMaxC{nm}", int(g.cstar_ord.dropna().max()))
e16 = extra[(extra.exp.isin(["kern", "perm"])) & (extra.c == 16) & (extra.ds != "arrhythmia") & (~extra.exhaustive)]
put("ord16Lo", f2(e16.ordered3.min())); put("ord16Hi", f2(e16.ordered3.max())); put("ord16Med", f2(e16.ordered3.median()))
r16 = e16.relpair
put("rel16Lo", pc(r16.min())); put("rel16Hi", pc(r16.max()))
sg = extra[(extra.exp.isin(["kern", "perm"])) & (extra.c >= 4) & (~extra.exhaustive)]
put("signMin", f3(sg.sign3.min()))
rs = pd.read_csv(os.path.join(OUT, "runsplit.csv"))
put("runsplitSD", f3(rs["diff"].std())); put("runsplitMaxAbs", f3(rs["diff"].abs().max()))
put("nSplitCells", len(rs))
ciw = (cells.O3_hi - cells.O3_lo)[cells.exp.isin(["kern", "perm"]) & (~cells.exhaustive)]
put("ciWidthMed", f3(ciw.median()))

# ------------------------------------------------------------------ H2
h2 = HYP["H2"]
put("hTwoPermN", h2["perm"]["n"]); put("hTwoPermContain", h2["perm"]["n_contains"])
put("hTwoPermMed", f2(h2["perm"]["median_slope"])); put("hTwoPermLo", f2(h2["perm"]["min_slope"])); put("hTwoPermHi", f2(h2["perm"]["max_slope"]))
put("hTwoPermContainExOne", h2["perm"]["n_contains_ex1"]); put("hTwoPermBandExOne", h2["perm"]["n_within_band_ex1"])
put("hTwoKernN", h2["kern"]["n"]); put("hTwoKernContain", h2["kern"]["n_contains"])
put("hTwoKernMed", f1(h2["kern"]["median_slope"])); put("hTwoKernLo", f1(h2["kern"]["min_slope"])); put("hTwoKernHi", f1(h2["kern"]["max_slope"]))
put("hTwoKernMedExOne", f2(h2["kern"]["median_slope_ex1"])); put("hTwoKernLoExOne", f2(h2["kern"]["min_slope_ex1"])); put("hTwoKernHiExOne", f2(h2["kern"]["max_slope_ex1"]))
put("hTwoKernContainExOne", h2["kern"]["n_contains_ex1"])
if "lev" in h2:
    put("hTwoLevN", h2["lev"]["n"]); put("hTwoLevMedExOne", f2(h2["lev"]["median_slope_ex1"]))
    put("hTwoLevLoExOne", f2(h2["lev"]["min_slope_ex1"])); put("hTwoLevHiExOne", f2(h2["lev"]["max_slope_ex1"]))
    put("hTwoLevMed", f2(h2["lev"]["median_slope"]))
# ------------------------------------------------------------------ H3
h3 = pd.read_csv(os.path.join(OUT, "h3_dimension.csv"))
put("hThreeN", len(h3)); put("hThreeHolds", int(h3.holds.sum()))
c8a = sw[sw.c == 8]
put("arrC8Lo", f2(c8a[c8a.ds == "arrhythmia"].O3.min())); put("arrC8Hi", f2(c8a[c8a.ds == "arrhythmia"].O3.max()))
put("othC8Lo", f2(c8a[c8a.ds != "arrhythmia"].O3.min()))
# ------------------------------------------------------------------ H4
h4 = HYP["H4"]; p4 = pd.read_csv(os.path.join(OUT, "h4_points.csv"))
put("hFourN", h4["n_cells"]); put("hFourMed", f2(h4["median_rho"])); put("hFourQ1", f2(h4["q25_rho"])); put("hFourQ3", f2(h4["q75_rho"]))
imp = p4[p4.O3 < 1 - 1e-9]
put("hFourImp", len(imp)); put("hFourPts", len(p4))
put("hFourImpG2", pc((imp.g < 2).mean())); put("hFourImpG3", pc((imp.g < 3).mean(), 1)); put("hFourImpG1", pc((imp.g < 1).mean()))
put("hFourGLt1", pc((p4.g < 1).mean())); put("hFourO3Ge3", f3(p4[p4.g >= 3].O3.mean())); put("hFourO3Lt1", f2(p4[p4.g < 1].O3.mean()))
put("hFourO3Lt05", f2(p4[p4.g < 0.5].O3.mean()))
# ------------------------------------------------------------------ H5
h5 = pd.read_csv(os.path.join(OUT, "h5_sources.csv"))
nd = h5[~h5.A_det]
put("hFiveN", len(nd)); put("hFiveDet", int(h5.A_det.sum()))
put("fiveALo", pc(nd.A.min(), 1)); put("fiveAHi", pc(nd.A.max(), 1)); put("fiveAMed", pc(nd.A.median(), 1))
bgv = nd.dropna(subset=["Bg"])
put("fiveBgLo", pc(bgv.Bg.min())); put("fiveBgHi", pc(bgv.Bg.max())); put("fiveBgMed", pc(bgv.Bg.median()))
put("fiveBgN", len(bgv)); put("fiveBgPos", int((bgv.BgA_lo > 0).sum()))
put("fiveBgRatioMed", f1((bgv.Bg / bgv.A).median())); put("fiveBgRatioMin", f1((bgv.Bg / bgv.A).min()))
rf_ = nd.dropna(subset=["F1"])
put("fiveF1Lo", pc(rf_.F1.min())); put("fiveF1Hi", pc(rf_.F1.max())); put("fiveF1Med", pc(rf_.F1.median()))
put("fiveF1N", len(rf_)); put("fiveF1Pos", int((rf_.F1A_lo > 0).sum()))
put("fiveFmPos", int((rf_.FmA_lo > 0).sum()))
put("fiveFmLo", pc(rf_.Fm.min())); put("fiveFmHi", pc(rf_.Fm.max()))
put("fiveF1RatioMed", f1((rf_.F1 / rf_.A).median())); put("fiveF1RatioMin", f1((rf_.F1 / rf_.A).min()))
put("fiveFmMinusF1MaxAbs", pc((rf_.Fm - rf_.F1).abs().max(), 1))
# bg-size sweep
bgc = cells[(cells.exp == "bg") | ((cells.exp == "kern") & (cells.c == 16) & (cells.ms == 0))].copy()
bgc = bgc[bgc.model.isin(["lr", "xgb", "mlp"]) & (bgc.ds != "arrhythmia")]
bgc.loc[bgc.exp == "kern", "mode"] = "fixed"; bgc.loc[bgc.exp == "kern", "B"] = 100
fx = bgc[(bgc["mode"] == "fixed") & (~bgc.exhaustive)]
put("bgFixedLo", f2(fx.O3.min())); put("bgFixedHi", f2(fx.O3.max()))
for B in [10, 50, 100, 200]:
    g = bgc[(bgc["mode"] == "redraw") & (bgc.B == B)]
    put(f"bgRedraw{B}Lo", f2(g.O3.min())); put(f"bgRedraw{B}Hi", f2(g.O3.max())); put(f"bgRedraw{B}Med", f2(g.O3.median()))
    put(f"bgRedraw{B}NAdeq", int((g.verdict == "adequate").sum())); put(f"bgRedraw{B}N", len(g))
# ------------------------------------------------------------------ H6
h6 = HYP["H6"]
for e, nm in [("kern", "K"), ("perm", "P")]:
    put(f"hSixAuc{nm}", f2(h6[e]["auc"])); put(f"hSixLo{nm}", f2(h6[e]["lo"])); put(f"hSixHi{nm}", f2(h6[e]["hi"]))
    put(f"hSixS0{nm}", pc(h6[e]["frac_s0"])); put(f"hSixBadS0{nm}", pc(h6[e]["frac_bad_s0"], 1)); put(f"hSixBadSpos{nm}", pc(h6[e]["frac_bad_s_pos"]))
    put(f"hSixBase{nm}", pc(h6[e]["base_bad"], 1)); put(f"hSixN{nm}", f"{h6[e]['n_points']:,}".replace(",", "{,}"))
put("hSixMedCellAucK", f2(h6["kern"]["median_cell_auc"])); put("hSixMedCellAucP", f2(h6["perm"]["median_cell_auc"]))
# ------------------------------------------------------------------ E1 / misc
e1 = pd.read_csv(os.path.join(OUT, "e1_kern_vs_perm.csv"))
put("eOneN", len(e1)); put("eOnePermBetter", int((e1.hi < 0).sum())); put("eOneKernBetter", int((e1.lo > 0).sum()))
put("eOneDiffLo", f2(e1["diff"].min())); put("eOneDiffHi", f2(e1["diff"].max()))
ms_ = pd.read_csv(os.path.join(OUT, "misc_discrimination.csv"))
put("identMin", f2(ms_.ident_top1.min())); put("identNon", f2(ms_[ms_.ds != "arrhythmia"].ident_top1.min()))
put("crossLo", f2(ms_.cross_instance_O3.min())); put("crossHi", f2(ms_.cross_instance_O3.max()))
put("crossMidHi", f2(ms_[ms_.ds != "arrhythmia"].cross_instance_O3.max()))
# ------------------------------------------------------------------ E4 leverage
if os.path.exists(os.path.join(OUT, "e4_lev.csv")):
    e4 = pd.read_csv(os.path.join(OUT, "e4_lev.csv"))
    for vs, nm in [("kern", "K"), ("perm", "P")]:
        g = e4[e4.vs == vs]
        put(f"eFour{nm}N", len(g)); put(f"eFour{nm}LevBetter", int((g.lo > 0).sum())); put(f"eFour{nm}LevWorse", int((g.hi < 0).sum()))
        put(f"eFour{nm}DiffLo", f3(g["diff"].min())); put(f"eFour{nm}DiffHi", f3(g["diff"].max()))
        put(f"eFour{nm}DiffMed", f3(g["diff"].median()))
        put(f"eFour{nm}Eq", int(((g.lo <= 0) & (g.hi >= 0)).sum()))
if os.path.exists(os.path.join(OUT, "e4_summary.json")):
    for k, v in json.load(open(os.path.join(OUT, "e4_summary.json"))).items():
        put(k, v)

with open(os.path.join(GEN, "numbers.tex"), "w") as f:
    f.write("% AUTO-GENERATED by code/make_tex.py -- do not edit\n\\makeatletter\n")
    for k, v in NUM.items():
        f.write(f"\\expandafter\\def\\csname nm@{k}\\endcsname{{{v}}}\n")
    f.write("\\makeatother\n\\newcommand{\\N}[1]{\\ifcsname nm@#1\\endcsname\\csname nm@#1\\endcsname\\else\\textbf{??#1??}\\fi}\n")
json.dump(NUM, open(os.path.join(OUT, "numbers.json"), "w"), indent=1)


# ------------------------------------------------------------------ tables
def cellstr(r):
    if r is None:
        return "--"
    if r.verdict == "deterministic":
        return "det."
    mark = {"adequate": "", "inconclusive": "$^\\ast$", "inadequate": "$^\\dagger$"}[r.verdict]
    return f"{r.O3:.2f} ({r.O3_lo:.2f}--{r.O3_hi:.2f}){mark}"


lines = ["\\begin{tabular}{llcccc}", "\\toprule",
         "dataset ($d$) & variant & LR & RF & XGB & MLP \\\\", "\\midrule"]
for ds in DATASETS:
    d = D_OF[ds]
    lines.append(f"{DSN[ds]} ({d}) & shap default & " + " & ".join(cellstr(cl("kauto", ds, k)) for k in MODELS) + " \\\\")
    if d > 10:
        lines.append(" & \\texttt{l1\\_reg=False} & " + " & ".join(cellstr(cl("kauto_nol1", ds, k)) for k in MODELS) + " \\\\")
    lines.append("\\addlinespace[2pt]")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(GEN, "tab_default.tex"), "w").write("\n".join(lines))

# c* table: coalition evaluations M* needed (set adequacy T=.9 / ordered adequacy)
def mstar(df, e, ds, kind, col):
    g = df[(df.exp == e) & (df.ds == ds) & (df.model == kind)]
    if not len(g) or pd.isna(g[col].iloc[0]):
        return "$>$max"
    return str(int(g[col].iloc[0]))

lines = ["\\begin{tabular}{llrrrrrrrr}", "\\toprule",
         " & & \\multicolumn{4}{c}{top-3 set} & \\multicolumn{4}{c}{top-3 ordered} \\\\",
         "\\cmidrule(lr){3-6}\\cmidrule(lr){7-10}",
         "dataset & expl. & LR & RF & XGB & MLP & LR & RF & XGB & MLP \\\\", "\\midrule"]
for ds in DATASETS:
    for e, en in [("kern", "Kernel"), ("perm", "Perm.")]:
        a = [mstar(cstar, e, ds, k, "M_cstar90") for k in MODELS]
        b = [mstar(cso, e, ds, k, "M_ord") for k in MODELS]
        lines.append(f"{DSN[ds] if e == 'kern' else ''} & {en} & " + " & ".join(a + b) + " \\\\")
    lines.append("\\addlinespace[2pt]")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(GEN, "tab_cstar.tex"), "w").write("\n".join(lines))

# threshold sensitivity of verdicts (kern/perm sweeps, non-exhaustive, valid c)
lines = ["\\begin{tabular}{lrrrrrr}", "\\toprule", " & \\multicolumn{3}{c}{Kernel} & \\multicolumn{3}{c}{Permutation} \\\\", "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}",
         "$c$ & $T{=}.8$ & $.9$ & $.95$ & $T{=}.8$ & $.9$ & $.95$ \\\\", "\\midrule"]
for c in [2, 4, 8, 16, 32, 64]:
    row = []
    for e in ["kern", "perm"]:
        g = cells[(cells.exp == e) & (cells.c == c) & (~cells.exhaustive) & (cells.ds != "arrhythmia")]
        for nm in ["80", "", "95"]:
            col = "verdict" + nm
            row.append(f"{int((g[col] == 'adequate').sum())}/{len(g)}")
    lines.append(f"{c} & " + " & ".join(row) + " \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(GEN, "tab_sens.tex"), "w").write("\n".join(lines))

# models / data table
lines = ["\\begin{tabular}{lrrrrrrrr}", "\\toprule", "dataset & $d$ & \\#train & pos.\\ rate & $N$ & AUC LR & RF & XGB & MLP \\\\", "\\midrule"]
for ds in DATASETS:
    i = infos[ds]; m = i["models"]
    nn = 30 if ds == "arrhythmia" else 50
    lines.append(f"{DSN[ds]} & {i['d']} & {i['n_train']:,} & {i['pos_rate_train']:.2f} & {nn} & " + " & ".join(f"{m[k + '_s0']['auc']:.2f}" for k in MODELS) + " \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(GEN, "tab_data.tex"), "w").write("\n".join(lines).replace(",", "{,}"))

# appendix: O3 pivot kern/perm/lev by c
for e in ["kern", "perm", "lev"]:
    g = cells[(cells.exp == e)]
    if not len(g):
        continue
    lines = ["\\begin{tabular}{llrrrrrrr}", "\\toprule", "dataset & model & $c{=}1$ & 2 & 4 & 8 & 16 & 32 & 64 \\\\", "\\midrule"]
    for ds in DATASETS:
        for k in MODELS:
            row = []
            for c in [1, 2, 4, 8, 16, 32, 64]:
                r = g[(g.ds == ds) & (g.model == k) & (g.c == c)]
                if not len(r):
                    row.append("--"); continue
                r = r.iloc[0]
                s = f"{r.O3:.2f}"
                if r.exhaustive: s = "\\textit{det.}"
                elif r.frac_blowup > 0: s = f"{s}$^\\ddagger$"
                row.append(s)
            lines.append(f"{DSN[ds] if k == 'lr' else ''} & {NAME[k]} & " + " & ".join(row) + " \\\\")
        lines.append("\\addlinespace[2pt]")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(GEN, f"tab_o3_{e}.tex"), "w").write("\n".join(lines))
print("numbers:", len(NUM))
