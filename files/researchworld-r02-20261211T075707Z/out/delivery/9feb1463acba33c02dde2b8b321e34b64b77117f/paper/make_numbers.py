"""Write paper/numbers.tex: every number quoted in the text, read from the result files by key.

Usage: python3 make_numbers.py RESULTS_DIR [--check]   (RESULTS_DIR holds h1_pit_tests*.csv, contrasts_regime.csv, ...)
With --check the file is not written; the script fails if numbers.tex differs from what the result files give.
Macro names say the statistic; the definition of each is the comment beside it.
"""
import os
import re
import sys

import numpy as np
import pandas as pd
from scipy import stats

R = sys.argv[1]
check = "--check" in sys.argv
M = {}


W = dict(zip("0123456789", ["Z", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]))


def put(name, val, fmt=None):
    name = "".join(W.get(ch, ch) for ch in name)  # macro names carry no digits
    if fmt is not None:
        val = format(val, fmt)
    M[name] = str(val).replace("-", "$-$") if isinstance(val, str) and val.startswith("-") else str(val)


def f(x, nd=2):
    s = f"{x:.{nd}f}"
    return s.replace("-", "$-$")


rd = lambda p: pd.read_csv(os.path.join(R, p))

# ---- H1: exact coverage law (h1_pit.py) --------------------------------------------------------------------
h = rd("h1_pit_tests.csv"); h = h[h.calibration == "split"]
put("hCont", len(h)); put("hContRej", int((h.ks_p_holm_reject | h.mean_p_holm_reject).sum()))
put("hContMinKS", f(h.ks_p.min(), 4)); put("hContMaxZ", f(h.mean_z.abs().max(), 1))
d = rd("h1_pit_tests_dm.csv"); d = d[d.calibration == "split"]
dr = d[d.tie_rule == "randomised"]; dc = d[d.tie_rule == "conservative"]
put("hDMrand", len(dr)); put("hDMrandRej", int((dr.ks_p_holm_reject | dr.mean_p_holm_reject).sum()))
put("hDMcons", len(dc)); put("hDMconsRej", int((dc.ks_p_holm_reject | dc.mean_p_holm_reject).sum()))
put("hDMminKS", f(d.ks_p.min(), 4))
t = rd("h1_pit_tests_ties.csv"); t = t[t.calibration == "split"]
tr = t[t.tie_rule == "randomised"]; tc = t[t.tie_rule == "conservative"]
put("hTieRand", len(tr)); put("hTieRandRej", int((tr.ks_p_holm_reject | tr.mean_p_holm_reject).sum()))
put("hTieCons", len(tc)); put("hTieConsRej", int((tc.ks_p_holm_reject | tc.mean_p_holm_reject).sum()))
k = rd("k10_out/h1_pit_tests.csv"); k = k[k.calibration == "split"]
put("hKten", len(k)); put("hKtenRej", int((k.ks_p_holm_reject | k.mean_p_holm_reject).sum()))

# tie panel: excess of the conservative over the randomised rule, raw Euclidean score (as Fig. 2c)
ct = pd.read_parquet(os.path.join(R, "tidy", "cases_ties.parquet"))
ct = ct[(ct.score_family == "alpha_power_lam1") & (ct.score_scale == "raw") & (ct.calibration == "split")]
key = ["N_votes", "n_cal", "rep"]
w = ct.pivot_table(index=key, columns="tie_rule", values="coverage_given_cal")
w["excess"] = w["conservative"] - w["randomised"]
w["tie_mass"] = ct[ct.tie_rule == "conservative"].set_index(key).tie_mass_at_quantile
g = w.groupby(["N_votes", "n_cal"])[["excess", "tie_mass"]].mean()
nm = {10: "Ten", 50: "Fifty", 100: "Hundred"}
for (N, n), r in g.iterrows():
    put(f"tieEx{nm[int(N)]}n{n}", f(r.excess, 4)); put(f"tieMass{nm[int(N)]}n{n}", f(r.tie_mass, 4))
put("tieRatioMin", f((g.tie_mass / g.excess).min(), 0)); put("tieRatioMax", f((g.tie_mass / g.excess).max(), 0))
rt1 = (g.tie_mass / g.excess).xs(100, level="n_cal")
put("tieRatioNcalMin", f(rt1.min(), 0)); put("tieRatioNcalMax", f(rt1.max(), 0))
put("tieExLessMass", int((g.excess <= g.tie_mass).all()))
put("tiePairs", len(w)); put("tieBoundPct", f(100 * (w.excess <= w.tie_mass).mean(), 1))
put("tieExNonneg", int((w.excess >= 0).all()))

# ---- efficiency (contrasts.py), delta_dim = 0.025, mass-matched oracle ----------------------------------------
c = rd("contrasts_regime.csv"); c = c[(c.delta_dim == 0.025) & (c.value == "eff")]
cm = c[c.reference_measure == "lam_half"]


def cell(contrast, regime, n_cal=500, df=cm):
    r = df[(df.contrast == contrast) & (df.regime == regime) & (df.n_cal == n_cal)]
    assert len(r) == 1, (contrast, regime, n_cal)
    return r.iloc[0]


for gen, nmg in [("LN-hom", "LNhom"), ("LN-het", "LNhet"), ("DIR", "DIR"), ("MIX", "MIX")]:
    for b, nb in [("0.03", "A"), ("0.1", "B"), ("0.3", "C"), ("0.6", "D")]:
        for con, nc in [("A[raw]", "A"), ("B[raw]", "B")]:
            put(f"v{nc}{nmg}{nb}", f(cell(con, f"{gen}|b{b}")["mean"], 2))
raw = cm[cm.contrast.isin(["A[raw]", "B[raw]"])]
put("vABmin", f(raw["mean"].min(), 2)); put("vABmax", f(raw["mean"].max(), 2))

put("vABratioMin", f(np.exp(raw["mean"].min()), 2)); put("vABratioMax", f(np.exp(raw["mean"].max()), 2))
put("nABEq", int((raw.verdict == "equivalent").sum())); put("nABAll", len(raw))
put("nABInc", int((raw.verdict == "inconclusive").sum()))
rb = c.groupby("regime").b_real_mean.mean()
put("bRealLoMin", f(rb[[i for i in rb.index if i.endswith("b0.03")]].min(), 3))
put("bRealLoMax", f(rb[[i for i in rb.index if i.endswith("b0.03")]].max(), 3))
put("bRealHiMin", f(rb[[i for i in rb.index if i.endswith("b0.6")]].min(), 2))
put("bRealHiMax", f(rb[[i for i in rb.index if i.endswith("b0.6")]].max(), 2))
# regimes (generator x b level, n_cal) in which A[raw] / B[raw] is above / below zero
for con, nc in [("A[raw]", "A"), ("B[raw]", "B")]:
    z = cm[cm.contrast == con]
    put(f"n{nc}Pos", int(((z.verdict == "different") & (z["mean"] > 0)).sum()))
    put(f"n{nc}Neg", int(((z.verdict == "different") & (z["mean"] < 0)).sum()))
    put(f"n{nc}Eq", int((z.verdict == "equivalent").sum()))
    put(f"n{nc}All", len(z))

# interaction of A on b (the pre-stated rule of H2)
ih = rd("interaction_h2.csv"); ih = ih[ih.reference_measure == "lam_half"]
for con, nc in [("A[raw]", "Raw"), ("A[learned_scale]", "Scaled")]:
    for gen, nmg in [("LN-hom", "LNhom"), ("LN-het", "LNhet"), ("DIR", "DIR"), ("MIX", "MIX")]:
        z = ih[(ih.contrast == con) & (ih.generator == gen)]
        put(f"slope{nc}{nmg}", int(((z.lo > 0)).sum()))
put("slopeRawLNhetMin", f(ih[(ih.contrast == "A[raw]") & (ih.generator == "LN-het")].slope.min(), 2))
put("slopeRawMIXmin", f(ih[(ih.contrast == "A[raw]") & (ih.generator == "MIX")].slope.min(), 2))
put("slopeRawMIXmax", f(ih[(ih.contrast == "A[raw]") & (ih.generator == "MIX")].slope.max(), 2))
for gen, nmg in [("LN-hom", "LNhom"), ("DIR", "DIR")]:
    z = ih[(ih.contrast == "A[raw]") & (ih.generator == gen)]
    put(f"slopeRaw{nmg}min", f(z.slope.min(), 2)); put(f"slopeRaw{nmg}max", f(z.slope.max(), 2))
_s5 = ih[(ih.contrast == "A[raw]") & (ih.n_cal == 500)].set_index("generator").slope
put("slopeBlendMIX", f((_s5["LN-hom"] + _s5["DIR"]) / 2, 2)); put("slopeMIXfive", f(_s5["MIX"], 2))

# reference measure: reversals among the contrasts of Table 2
rv = rd("reversals.csv")
five = ["A[raw]", "B[raw]", "A[learned_scale]", "B[learned_scale]", "S[lam0.5]"]
rv5 = rv[rv.contrast.isin(five)]
put("revN", int(rv5.reversal.sum())); put("revOf", len(rv5))
put("revMeas3", int(((rv5.n_measures == 3) & rv5.reversal).sum())); put("revOf3", int((rv5.n_measures == 3).sum()))
# sign of A[raw] at the primary measure against the Euclidean and the Aitchison measure (the three measures disagree)
ca = c[c.contrast == "A[raw]"]
for mname, nmm in [("aitchison_lam0", "Zero"), ("lam_half", "Half"), ("euclid_lam1", "One")]:
    z = ca[ca.reference_measure == mname]
    put(f"mA{nmm}Pos", int(((z.verdict == "different") & (z["mean"] > 0)).sum()))
    put(f"mA{nmm}Neg", int(((z.verdict == "different") & (z["mean"] < 0)).sum()))
    put(f"mA{nmm}Undef", int((z.verdict == "undefined").sum()))
# scale: S at the primary measure
for con, nc in [("S[lam0.5]", "S"), ("S2[lam0.5; equal total n]", "Stwo")]:
    z = cm[cm.contrast == con]
    put(f"n{nc}Eq", int((z.verdict == "equivalent").sum())); put(f"n{nc}Neg", int(((z.verdict == "different") & (z["mean"] < 0)).sum()))
    put(f"n{nc}Pos", int(((z.verdict == "different") & (z["mean"] > 0)).sum())); put(f"n{nc}All", len(z))

# ---- conditional coverage (h4_gap.py) -----------------------------------------------------------------------------
g4 = rd("h4_gap_contrasts.csv")
e = g4[(g4.score_family == "alpha_power_lam1") & (g4.slab_type == "entropy")]
for con, nc in [("raw - learned_scale [equal n_cal]", "Learned"), ("raw - mondrian", "Mond")]:
    for n in (100, 500, 2000):
        z = e[(e.contrast == con) & (e.n_cal == n)]
        put(f"gEq{nc}{n}", int((z.verdict == "equivalent").sum())); put(f"gAll{nc}{n}", len(z))
        put(f"gPos{nc}{n}", int(((z.verdict == "different") & (z["mean"] > 0)).sum()))
z = e[(e.contrast == "raw - learned_scale [equal n_cal]") & (e.n_cal == 500)]
put("gRawMin", f(z.G_a_mean.min(), 3)); put("gRawMax", f(z.G_a_mean.max(), 3))
z = e[(e.contrast == "raw - mondrian") & (e.n_cal == 500)]
put("gMondDiffMax", f(z["mean"].max(), 3))
put("gMondDiffRegimes", ", ".join(sorted(z[z.verdict == "different"].regime.str.replace("|b", " b=", regex=False))))
za = g4[(g4.score_family == "alpha_power_lam1") & (g4.slab_type == "argmax") & (g4.contrast == "raw - mondrian") & (g4.n_cal == 500)]
za = za[(za.verdict == "different") & (za["mean"] > 0)]
put("gArgMondDiffRegimes", ", ".join(sorted(za.regime.str.replace("|b", " b=", regex=False)))); put("gArgMondDiffMax", f(za["mean"].max(), 3))
for st, nm in [("argmax", "Arg"), ("boundary_proximity", "Bnd")]:
    for con, nc in [("raw - learned_scale [equal n_cal]", "Learned"), ("raw - mondrian", "Mond")]:
        z = g4[(g4.score_family == "alpha_power_lam1") & (g4.slab_type == st) & (g4.contrast == con) & (g4.n_cal == 500)]
        put(f"g{nm}Eq{nc}", int((z.verdict == "equivalent").sum())); put(f"g{nm}All{nc}", len(z))
        put(f"g{nm}Pos{nc}", int(((z.verdict == "different") & (z["mean"] > 0)).sum()))
        put(f"g{nm}Neg{nc}", int(((z.verdict == "different") & (z["mean"] < 0)).sum()))
        put(f"g{nm}Max{nc}", f(z["mean"].max(), 3)); put(f"g{nm}Min{nc}", f(z["mean"].min(), 3))
    put(f"g{nm}RawMax", f(z.G_a_mean.max(), 3))
z = g4[(g4.score_family == "alpha_power_lam1") & (g4.slab_type == "argmax") & (g4.contrast == "raw - learned_scale [equal n_cal]") & (g4.n_cal == 500)]
put("gArgPosMin", f(z[(z.verdict == "different") & (z["mean"] > 0)]["mean"].min(), 3)); put("gArgNegMax", f(-z[(z.verdict == "different") & (z["mean"] < 0)]["mean"].min(), 3))
put("gArgPosRegimes", ", ".join(sorted(z[(z.verdict == "different") & (z["mean"] > 0)].regime.str.replace("|b", " b=", regex=False))))
rt = rd("h4_gap_rate.csv"); rt = rt[(rt.slab_type == "entropy") & (rt.score_family == "alpha_power_lam1") & (rt.method == "raw|split")]
put("gRateMin", f(rt.slope_logG_logn.min(), 2)); put("gRateMax", f(rt.slope_logG_logn.max(), 2))

# ---- K = 10 (addendum B) -----------------------------------------------------------------------------------------
k10 = rd("k10_out/contrasts_regime.csv"); k10 = k10[(k10.delta_dim == 0.025) & (k10.value == "eff") & (k10.reference_measure == "lam_half")]
kab = k10[k10.contrast.isin(["A[raw]", "B[raw]"])]
put("kAll", len(kab)); put("kNot", int((kab.verdict == "not tested").sum())); put("kUndef", int((kab.verdict == "undefined").sum()))
put("kTested", int(kab.verdict.isin(["different", "equivalent", "inconclusive"]).sum()))
kh = k10[k10.contrast == "A_half[raw]"]
put("khAll", len(kh)); put("khTested", int(kh.verdict.isin(["different", "equivalent", "inconclusive"]).sum()))
put("khNot", int((kh.verdict == "not tested").sum())); put("khUndef", int((kh.verdict == "undefined").sum()))
put("kReps", 60)
# sign agreement of A_half[raw] (lambda=0 vs 1/2, m_1/2) between K=3 and K=10 on the same (regime, n_cal) with both tested
k3h = cm[cm.contrast == "A_half[raw]"].set_index(["regime", "n_cal"])
k10h = kh.set_index(["regime", "n_cal"])
both = k10h[k10h.verdict == "different"].join(k3h[["mean", "verdict"]], rsuffix="_k3", how="inner")
both = both[both.verdict_k3 == "different"]
put("kAgreeN", int((np.sign(both["mean"]) == np.sign(both["mean_k3"])).sum())); put("kAgreeOf", len(both))


# ---- real compositions (real_analysis.py) -----------------------------------------------------------------------
s = rd("real/real_summary.csv")
main = ["cifar10h-good", "cifar10h-weak", "snli-deberta", "snli-minilm", "mnli-deberta", "mnli-minilm"]
s5 = s[(s.n_cal == 500) & s.case.isin(main)]
lam1 = s5[s5.method == "raw|1.0"]
put("rCovMin", f(lam1["cov"].min(), 3)); put("rCovMax", f(lam1["cov"].max(), 3))
zz = s[s.case.isin(main) & s.method.isin(["raw|0.0", "raw|0.5", "raw|1.0", "norm|1.0"]) & s.z_vs_expected.notna()]
put("rZmax", f(zz.z_vs_expected.abs().max(), 1)); put("rZn", len(zz))
nc = s5[s5.method == "nocf"]
put("rNocfMin", f(nc["cov"].min(), 3)); put("rNocfMax", f(nc["cov"].max(), 2))
cl = s5[s5.method.isin(["raw|0.0", "raw|0.5", "raw|1.0"])]
cif, nli = cl[cl.case.str.startswith("cifar")], cl[~cl.case.str.startswith("cifar")]
put("rCifVsMin", f(cif.logcount_vs_nocf.min(), 1)); put("rCifVsMax", f(cif.logcount_vs_nocf.max(), 1))
put("rNliVsMin", f(nli.logcount_vs_nocf.min(), 1)); put("rNliVsMax", f(nli.logcount_vs_nocf.max(), 1))
for cs, nm in [("cifar10h-good", "Good"), ("cifar10h-weak", "Weak")]:
    c1 = cif[cif.case == cs]
    put(f"rCif{nm}VsMin", f(c1.logcount_vs_nocf.min(), 1)); put(f"rCif{nm}VsMax", f(c1.logcount_vs_nocf.max(), 1))
    put(f"rNocf{nm}", f(nc[nc.case == cs]["cov"].iloc[0], 2))
# size of the whole lattice (lattice_size.py -> real_lattice_size.csv); ratio = mean log count / ln lattice size of the case
ls = rd("real/real_lattice_size.csv").set_index("case")
put("rLatCif", f(ls.loc["cifar10h-good", "ln_lattice_mean"], 1)); put("rLatNli", f(ls.loc["snli-deberta", "ln_lattice_mean"], 2))
for cs, nm in [("cifar10h-good", "CifGood"), ("cifar10h-weak", "CifWeak")]:
    c1 = cl[cl.case == cs]; r1 = c1.logcount / ls.loc[cs, "ln_lattice_mean"]
    put(f"rFr{nm}Min", f(r1.min(), 2)); put(f"rFr{nm}Max", f(r1.max(), 2))
    put(f"rLc{nm}Min", f(c1.logcount.min(), 1)); put(f"rLc{nm}Max", f(c1.logcount.max(), 1))
    put(f"rNocfLc{nm}", f(nc[nc.case == cs].logcount.iloc[0], 1))
nl = cl[~cl.case.str.startswith("cifar")]; nl_r = nl.logcount / nl.case.map(ls.ln_lattice_mean)
put("rFrNliMin", f(nl_r.min(), 2)); put("rFrNliMax", f(nl_r.max(), 2))
nn = nc[~nc.case.str.startswith("cifar")]; nn_r = nn.logcount / nn.case.map(ls.ln_lattice_mean)
put("rFrNocfNliMin", f(nn_r.min(), 2)); put("rFrNocfNliMax", f(nn_r.max(), 2))
# the range of the log count among the raw lambda in {0, 1/2, 1}, per case: spread over scores relative to the lattice
sp = cl[cl.case.str.startswith("cifar")].groupby("case").logcount.agg(lambda v: v.max() - v.min())
put("rSpreadCifMax", f(sp.max(), 1))
put("rSpreadCifFactor", f(np.exp(sp.max()), 1))
# gap to the whole lattice in nats, ln(lattice) - mean log count, and the share of lattice points exp(-gap), raw lambda in {0, 1/2, 1}
gp = cl.assign(gap=cl.case.map(ls.ln_lattice_mean) - cl.logcount); gp["share"] = np.exp(-gp.gap)
for cs, nm in [("cifar10h-good", "CifGood"), ("cifar10h-weak", "CifWeak")]:
    g1 = gp[gp.case == cs]
    put(f"rGap{nm}Max", f(g1.gap.max(), 1)); put(f"rShare{nm}Min", f"{100 * g1.share.min():.0f}\\%"); put(f"rShare{nm}Max", f"{100 * g1.share.max():.0f}\\%")
gc = gp[gp.case.str.startswith("cifar")]
put("rShareCifMin", f"{100 * gc.share.min():.0f}\\%"); put("rShareCifMax", f"{100 * gc.share.max():.0f}\\%")
gn = gp[~gp.case.str.startswith("cifar")]
put("rGapNliMax", f(gn.gap.max(), 1)); put("rShareNliMin", f"{100 * gn.share.min():.0f}\\%"); put("rShareNliMax", f"{100 * gn.share.max():.0f}\\%")
fl = s[(s.n_cal == 500) & (s.method == "raw|1.0")].set_index("case")
for cs in ["F1", "F2", "F1m", "F2m"]:
    r = fl.loc[cs]
    put(f"r{cs}cov", f(r["cov"], 3)); put(f"r{cs}lo", f(r.cov_ci_item_lo, 3)); put(f"r{cs}hi", f(r.cov_ci_item_hi, 3))
put("rBreaks", ", ".join(sorted(fl[fl.breaks_item_ci == True].index)))
put("rBreaksN", int((fl.breaks_item_ci == True).sum()))
bx = s5[s5.method == "box|bonf"]; el = s5[s5.method == "raw|ell"]
put("rBoxMin", f(bx["cov"].min(), 2)); put("rBoxMax", f(bx["cov"].max(), 2))
put("rEllMin", f(el["cov"].min(), 3)); put("rEllMax", f(el["cov"].max(), 3))
rc = rd("real/real_contrasts.csv")
rcm = rc[(rc.n_cal == 500) & rc.case.isin(main)]
for B_, nb in [("raw|0.0", "Zero"), ("raw|0.5", "Half")]:
    z = rcm[(rcm.A == B_) & (rcm.B == "raw|1.0")]
    put(f"rc{nb}All", len(z)); put(f"rc{nb}Diff", int((z.verdict == "different").sum()))
    put(f"rc{nb}Neg", int(((z.verdict == "different") & (z.diff_item < 0)).sum()))
    put(f"rc{nb}Eq", int((z.verdict == "equivalent").sum()))
    put(f"rc{nb}Min", f((z.diff_item / (z.K - 1)).min(), 3)); put(f"rc{nb}Max", f((z.diff_item / (z.K - 1)).max(), 3))
put("rSplits", int(s.n_splits.max()))

# ---- controls after the main grid: C5a leak, C5b zero floor, C6 no-conformal, C7 decision rule (DESIGN addendum C, C.1) ----
def blevel(b):
    return np.where(b < 0.05, 0.03, np.round(b, 1))

lk = rd("c5_leak.csv"); lk["bl"] = blevel(lk.b_target)   # c5_leak.py: mean over replications of the stored leak_fraction
k3 = lk[(lk.K == 3) & (lk.n_cal == 500)]; k10 = lk[lk.K == 10]
put("lkRows", len(lk)); put("lkDiffExcl", int(lk.diff_excludes_0.sum())); put("lkDiffPos", int((lk.diff_lo > 0).sum()))
put("lkCellsThree", len(k3)); put("lkCellsTen", len(k10))
big = k3[k3.bl >= 0.3]
put("lkHalfBigMin", f(big["leak_lam0.5"].min())); put("lkHalfBigMax", f(big["leak_lam0.5"].max()))
put("lkHalfSubst", int((k3["class_lam0.5"] == "substantial").sum())); put("lkHalfNegl", int((k3["class_lam0.5"] == "negligible").sum()))
put("lkOneMin", f(k3["leak_lam1"].min())); put("lkOneMax", f(k3["leak_lam1"].max()))
put("lkOneSubst", int((k3["class_lam1"] == "substantial").sum()))
put("lkOneTenMin", f(k10["leak_lam1"].min())); put("lkOneTenMax", f(k10["leak_lam1"].max()))
put("lkOneTenBsixMin", f(k10[k10.bl == 0.6]["leak_lam1"].min()))

dz = rd("c5_deltaz.csv"); dz["bl"] = blevel(dz.b_target)
cell = dz.groupby(["generator", "bl"])
put("dzCells", len(cell)); put("dzSens", int((~cell.cell_delta_z_insensitive.first()).sum()))
put("dzBestChg", int((cell.best_lam_of_0_half_1.nunique() > 1).sum()))
pa = dz.pivot_table(index=["generator", "bl"], columns="zero_floor", values="A_mean")
put("dzMaxMove", f((pa.max(axis=1) - pa.min(axis=1)).max()))
put("dzDIRCAlo", f(pa.loc[("DIR", 0.3), 1e-6])); put("dzDIRChi", f(pa.loc[("DIR", 0.3), 1e-2]))
put("dzDIRDhi", f(pa.loc[("DIR", 0.6), 1e-2])); put("dzMIXDhi", f(pa.loc[("MIX", 0.6), 1e-2]))
put("dzNinRep", int(dz.n_rep.max()))
rng = pa.max(axis=1) - pa.min(axis=1)
put("dzRngOver", int((rng > 0.05).sum()))
for g_ in ["DIR", "MIX", "LN-het", "LN-hom"]:
    put("dzRngMax" + g_.replace("-", ""), f(rng.loc[g_].max(), 3))
di = rd("c5_deltaz_interaction.csv")
for g, nm in [("DIR", "DIR"), ("LN-het", "LNhet"), ("LN-hom", "LNhom"), ("MIX", "MIX")]:
    x = di[di.generator == g].set_index("zero_floor")
    put(f"dzSlope{nm}Min", f(x.slope.min())); put(f"dzSlope{nm}Max", f(x.slope.max()))
    put(f"dzSlope{nm}Pos", int(x.positive_supported.sum()))
    for fl, tag in [(1e-6, "E6"), (1e-3, "E3"), (1e-2, "E2")]:
        put(f"dzSlope{nm}{tag}", f(x.loc[fl, "slope"], 3 if (nm, fl) == ("DIR", 1e-3) else 2))
sm = rd("c5_retest/summary.csv")
h1 = sm[sm.item == "H1 Holm rejections KS+mean (all / lambda=0)"]
put("dzH1Rej", int(sum(int(v.split("/")[0]) for v in h1.value)))
put("dzH1N", int(sm[sm.item == "H1 tests (all / lambda=0)"].value.iloc[0].split("/")[0]))
rv = sm[sm.item == "H3 reversal share, contrasts that involve lambda=0"].value
put("dzRevMin", min(int(v.split("/")[0]) for v in rv)); put("dzRevMax", max(int(v.split("/")[0]) for v in rv))
put("dzRevOf", int(rv.iloc[0].split("/")[1]))

c6 = rd("c6_cells.csv"); m6 = c6[c6.part == "main"]; dl = c6[c6.part == "dial"]
put("cSixMain", len(m6)); put("cSixAll", len(c6))
put("cNomMin", f(m6.cov_nominal_ellipsoid.min())); put("cNomMax", f(m6.cov_nominal_ellipsoid.max()))
put("cNomOut", int((m6.class_nominal_ellipsoid == "loses").sum()))
put("cNomBelow", int((m6.cov_nominal_ellipsoid_hi < 0.88).sum())); put("cNomAbove", int((m6.cov_nominal_ellipsoid_lo > 0.92).sum()))
ab = m6[m6.cov_nominal_ellipsoid_lo > 0.92].cov_nominal_ellipsoid
put("cNomAboveMin", f(ab.min())); put("cNomAboveMax", f(ab.max()))
put("cNomHiMax", f(m6[m6.cov_nominal_ellipsoid_hi < 0.88].cov_nominal_ellipsoid.max()))
put("cConfKeeps", int(((c6.class_conf_mahalanobis == "keeps") & (c6.class_conf_lam0_raw == "keeps")).sum()))
put("cConfMin", f(min(c6.cov_conf_mahalanobis.min(), c6.cov_conf_lam0_raw.min()), 3))
put("cConfMax", f(max(c6.cov_conf_mahalanobis.max(), c6.cov_conf_lam0_raw.max()), 3))
ds = rd("c6_dial_slopes.csv").set_index("statistic")
put("cDialG0", f(ds.loc["cov_nominal_ellipsoid", "mean_g0"], 3)); put("cDialG16", f(ds.loc["cov_nominal_ellipsoid", "mean_g1.6"], 3))
put("cDialSlope", f(ds.loc["cov_nominal_ellipsoid", "slope_per_unit_gamma"], 3))
put("cDialLo", f(ds.loc["cov_nominal_ellipsoid", "lo"], 3)); put("cDialHi", f(ds.loc["cov_nominal_ellipsoid", "hi"], 3))
put("cVDiff", int((m6.V_verdict == "different").sum())); put("cVNeg", int(((m6.V_verdict == "different") & (m6.V_mean < 0)).sum()))
put("cVMin", f(m6.V_mean.min(), 3)); put("cVMaxPos", f(m6.V_mean.max(), 3))
put("cVDiffMax", f(m6[m6.V_verdict == "different"].V_mean.max(), 3)); put("cVSlope", f(ds.loc["V", "slope_per_unit_gamma"], 3)); put("cVSlopeLo", f(ds.loc["V", "lo"], 3)); put("cVSlopeHi", f(ds.loc["V", "hi"], 3))

c7 = rd("c7_rule.csv").set_index(["validation", "method"])
for v, vn in [("logo", "L"), ("lobo", "B")]:
    for m_, mn in [("rule", "Rule"), ("N0", "NZ"), ("N1", "NO"), ("NH", "NH"), ("NF", "NF")]:
        put(f"cReg{vn}{mn}", f(c7.loc[(v, m_), "mean_regret"], 3))
        if m_ != "rule":
            put(f"cDiff{vn}{mn}Lo", f(c7.loc[(v, m_), "diff_lo"], 3)); put(f"cDiff{vn}{mn}Hi", f(c7.loc[(v, m_), "diff_hi"], 3))
put("cCellsC", int(c7.loc[("logo", "rule"), "n_cells"]))
cg = rd("c7_by_generator.csv").set_index("generator")
for g, nm in [("DIR", "DIR"), ("LN-het", "LNhet"), ("LN-hom", "LNhom"), ("MIX", "MIX")]:
    for col, tag in [("regret_rule", "Rule"), ("regret_N0", "NZ"), ("regret_NH", "NH"), ("regret_N1", "NO")]:
        put(f"cGen{nm}{tag}", f(cg.loc[g, col], 3))
put("cGenRuleBest", int((cg.regret_rule <= cg[["regret_N0", "regret_N1", "regret_NH", "regret_NF"]].min(axis=1)).sum()))
put("cFolds", len(cg))
kt = rd("c7_k10_transfer.csv")
put("cTenCells", len(kt)); put("cTenEval", int(kt.rule_evaluable.sum()))
ev = kt[kt.rule_evaluable]; ln = ev[ev.generator.isin(["LN-het", "LN-hom"])]
put("cTenLNmin", f(ln.regret_rule.min())); put("cTenLNmax", f(ln.regret_rule.max()))
put("cTenMIXmax", f(ev[ev.generator == "MIX"].regret_rule.max(), 3))
cs = rd("c7_cases.csv"); cb = cs[cs.comparison == "rule_minus_best"]
put("cCases", len(cb)); put("cCasesBest", int(cb.rule_is_best.sum()))
put("cCasesMin", f(cb.diff_item.min())); put("cCasesMax", f(cb.diff_item.max()))
cd = rd("c7_deltaz.csv"); cd = cd[cd.zero_floor == 1e-2].set_index("method")
put("cDzRule", f(cd.loc["rule", "mean_regret"], 3)); put("cDzNZ", f(cd.loc["N0", "mean_regret"], 3))
put("cDzDiffLo", f(cd.loc["N0", "diff_lo"], 3)); put("cDzDiffHi", f(cd.loc["N0", "diff_hi"], 3))
put("cDzCells", int(cd.loc["rule", "n_cells"]))

# ---- addendum D1: MIX with constant weight (mixw_slopes.csv, mixw_blend.csv) ---------------------------------
ms = rd("mixw_slopes.csv").set_index("source"); mb = rd("mixw_blend.csv").set_index("comparison")
for src, nm in [("MIX-w0", "WZero"), ("MIX-w0.5", "WHalf"), ("MIX-w1", "WOne"), ("main MIX (covariate-dependent w)", "WMain")]:
    nd = 3 if nm == "WOne" else 2
    put(f"mix{nm}", f(ms.loc[src, "slope"], nd)); put(f"mix{nm}Lo", f(ms.loc[src, "lo"], nd)); put(f"mix{nm}Hi", f(ms.loc[src, "hi"], nd))
b1 = mb.loc["d1 (primary)"]; b2 = mb.loc["d2"]
put("mixBlend", f(b1.blend)); put("mixBlendLo", f(b1.blend_lo)); put("mixBlendHi", f(b1.blend_hi))
put("mixDOne", f(b1["diff"], 3)); put("mixDOneLo", f(b1.diff_lo, 3)); put("mixDOneHi", f(b1.diff_hi, 3))
put("mixDTwo", f(b2["diff"])); put("mixDTwoLo", f(b2.diff_lo)); put("mixDTwoHi", f(b2.diff_hi))
put("mixDOneSecLo", f(mb.loc["d1 (secondary reference)"].diff_lo)); put("mixDOneSecHi", f(mb.loc["d1 (secondary reference)"].diff_hi))
put("mixWReps", int(ms.loc["MIX-w0", "n_rep_per_regime"]))

# ---- addendum D2: region baselines on the K = 3 grid (k3_baselines_*.csv) -----------------------------------
kc_all = rd("k3_baselines_counts.csv"); kc = kc_all[kc_all.measure == "m_half"].set_index(["baseline", "comparator"])
k1 = kc_all[kc_all.measure == "m1"].set_index(["baseline", "comparator"])
for bl, nb in [("ell", "Ell"), ("box_bonf", "Box"), ("cqr_bonf", "Cqr")]:
    put(f"kbMOne{nb}BestMore", int(k1.loc[(bl, "best_of_3"), "more efficient"]))
for bl, nb in [("ell", "Ell"), ("box_bonf", "Box"), ("cqr_bonf", "Cqr")]:
    for cp, nc in [("lam0", "Zero"), ("lam05", "Half"), ("lam1", "One"), ("best_of_3", "Best")]:
        r = kc.loc[(bl, cp)]
        put(f"kb{nb}{nc}Eq", int(r["equivalent"])); put(f"kb{nb}{nc}Less", int(r["less efficient"]))
        put(f"kb{nb}{nc}More", int(r["more efficient"])); put(f"kb{nb}{nc}Inc", int(r["inconclusive"]))
put("kbBestMoreMax", max(int(kc.loc[(b, "best_of_3"), "more efficient"]) for b in ["ell", "box_bonf", "cqr_bonf"]))
kcl = rd("k3_baselines_cells.csv")
put("kbCells", int(kcl[kcl.method == "ell"].shape[0])); put("kbReps", int(kcl.n_rep.min()))
for bl, nb in [("ell", "Ell"), ("box_bonf", "Box"), ("cqr_bonf", "Cqr")]:
    z = kcl[kcl.method == bl]; put(f"kb{nb}CovMin", f(z["cov"].min(), 3)); put(f"kb{nb}CovMax", f(z["cov"].max(), 3))
z = kcl[kcl.method.isin(["lam0", "lam05", "lam1"])]; put("kbBallCovMin", f(z["cov"].min(), 3)); put("kbBallCovMax", f(z["cov"].max(), 3))
kp = rd("k3_baselines_paired.csv"); kp = kp[(kp.measure == "m_half") & (kp.baseline == "cqr_bonf") & (kp.comparator == "lam1") & (kp.verdict == "different") & (kp.mean_diff < 0)]
put("kbCqrMoreCells", len(kp))
put("kbCqrEqOrLess", int(kc.loc[("cqr_bonf", "lam1"), "equivalent"]) + int(kc.loc[("cqr_bonf", "lam1"), "less efficient"]))
kq = rd("k3_baselines_paired.csv"); kq = kq[(kq.measure == "m_half") & (kq.baseline == "cqr_bonf") & (kq.comparator == "lam1") & (kq.verdict == "different") & (kq.mean_diff > 0)]
put("kbCqrLessDIR", int((kq.generator == "DIR").sum())); put("kbCqrLessOther", int((kq.generator != "DIR").sum()))
assert set(kq[kq.generator != "DIR"].generator) <= {"MIX"} and len(kq) == int(kc.loc[("cqr_bonf", "lam1"), "less efficient"])
put("kbCqrLessOtherB", f(float(kq[kq.generator != "DIR"].b_target.iloc[0]), 1))

out = "% generated by make_numbers.py from the result files; do not edit\n" + "".join(
    f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in M.items())
bad = [k for k in M if not re.fullmatch(r"[A-Za-z]+", k)]
assert not bad, bad
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers.tex")
if check:
    assert open(p).read() == out, "numbers.tex is stale"
    print("numbers.tex matches the result files")
else:
    open(p, "w").write(out)
    print(out)
