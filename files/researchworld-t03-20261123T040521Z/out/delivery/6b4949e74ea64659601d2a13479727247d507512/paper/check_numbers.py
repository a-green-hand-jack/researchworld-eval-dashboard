"""Recompute the headline numbers quoted in the paper from results/ and fail if the text does not contain them.
usage: python3 paper/check_numbers.py   (from the repository root)
Each check builds the expected string from a result file and looks for it in the named section source."""
import sys, re
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

R, S = "results/", "paper/sections/"
text = {f: open(S + f + ".tex").read().replace("\n", " ") for f in
        ("abstract", "intro", "setup", "experiments", "discussion", "appendix")}
bad = []

def h(x, nd=2):
    return str(Decimal(repr(round(float(x), 9))).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP))

def pct(x):
    return h(100 * float(x), 0)

def rng(lo, hi, f=h, sep="--"):
    return f(lo) + sep + f(hi)

def need(sec, s, what):
    if s not in text[sec]:
        bad.append(f"{sec}: '{s}' ({what}) not found")

v = pd.read_csv(R + "verdicts_R20.csv")
t2 = pd.read_csv(R + "verdicts_T2.csv")
main = v[v.group.str.contains("_dfull_") & ~v.group.str.contains("logit") & (v.k == 3)]
def sel(df, arm, budget, ds):
    return df[(df.arm == arm) & (df.budget == budget) & df.group.str.startswith(ds)]
acs, ger = "ACSEmployment", "german"
dflt = lambda ds: sel(main, "kshap_default", "x1", ds)
off = lambda ds: sel(main, "kshap_l1off", "x1", ds)
assert len(dflt(acs)) == 3 and len(dflt(ger)) == 3

# abstract and introduction
a = dflt(acs)
need("abstract", pct(a.mean_r.mean()) + "\\% of runs on average on ACS", "ACS default mean r3")
need("abstract", rng(100 * a.U_delta10.min(), 100 * a.U_delta10.max(), lambda x: h(x, 0)) + "\\% tail", "ACS unreliable share")
g = dflt(ger)
need("abstract", rng(g.mean_r.min(), g.mean_r.max(), pct) + "\\% on German", "German default r3")
o = off(ger)
need("abstract", rng(o.mean_r.min(), o.mean_r.max(), pct) + "\\%", "German l1 off r3")
need("intro", rng(g.mean_r.min(), g.mean_r.max(), pct) + "\\% of runs", "German default r3")
need("intro", rng(o.mean_r.min(), o.mean_r.max(), pct) + "\\%", "German l1 off r3")
need("intro", "rerun stability " + rng(g.nog.min(), g.nog.max()), "German default Nogueira")
# Section 5.2 (default, tail, failure)
import glob
need("experiments", "between %s and %s for the three model classes" % (h(a.mean_r.min(), 3), h(a.mean_r.max(), 3)), "ACS mean r3")
need("experiments", "the unreliable share reaches " + h(a.U_hi.max()), "ACS U upper limit")
need("experiments", "Spearman correlation " + rng(dflt("").spearman_r_ztrue.min(), dflt("").spearman_r_ztrue.max()) + " on the six cells", "Spearman r3 vs z")
need("experiments", rng(g.mean_r.min(), g.mean_r.max()) + " and " + rng(100 * g.U_delta10.min(), 100 * g.U_delta10.max(), lambda x: h(x, 0)) + "\\% of instances are unreliable", "German r3 and U")
k5 = v[v.group.str.contains("_dfull_") & ~v.group.str.contains("logit") & (v.k == 5) & (v.arm == "kshap_default")]
need("experiments", "top-5 is exact in %s of runs, against %s on ACS" % (h(k5[k5.group.str.startswith(ger)].mean_r.mean()), h(k5[k5.group.str.startswith(acs)].mean_r.mean())), "k=5")
dc = pd.read_csv(R + "dcurve_summary.csv"); dc = dc[(dc.arm == "kshap_default") & (dc.scale == "prob") & (dc.n_seeds == 3)]
dc = dc.assign(F3=1 - dc.U_delta10)
def F(ds, dd): z = dc[(dc.dataset == ds) & (dc.d == dd)].F3; return rng(z.min(), z.max())
need("experiments", "$F_3$ " + rng(dc[dc.d == 12].F3.min(), dc[dc.d == 12].F3.max()) + ")", "d=12 F3")
need("experiments", "falls to %s at $d=16$ on ACS and %s at $d=20$ on German" % (F(acs, 16), F(ger, 20)), "d-curve")
need("experiments", "is " + rng(g.nog.min(), g.nog.max()) + " on German Credit", "Nogueira default German")
need("experiments", "corrected estimator's (" + rng(o.nog.min(), o.nog.max()) + ")", "Nogueira l1 off")
need("experiments", "although $r_3$ is " + rng(g.mean_r.min(), g.mean_r.max()), "r3 German")
bs = dflt("")
need("experiments", "%s\\%% already have a wrong top-3 in the \\emph{mean} of the reruns, against %s\\%% on ACS" % (rng(100 * bs[bs.group.str.startswith(ger)].C5_bias_share.min(), 100 * bs[bs.group.str.startswith(ger)].C5_bias_share.max(), lambda x: h(x, 0)), rng(100 * bs[bs.group.str.startswith(acs)].C5_bias_share.min(), 100 * bs[bs.group.str.startswith(acs)].C5_bias_share.max(), lambda x: h(x, 0))), "bias share")
c5 = pd.read_csv(R + "c5_split_R20.csv"); c5 = c5[c5.group.str.startswith("german_dfull") & ~c5.group.str.contains("logit")]
need("experiments", "%s\\%% (by cell) are wrong in the mean" % rng(100 * c5.trunc_bias.min(), 100 * c5.trunc_bias.max(), lambda x: h(x, 0)), "C5 trunc")
assert c5.other_bias.max() < 0.03
need("experiments", "the other %s\\%% are right in the mean" % rng(100 * c5.noise.min(), 100 * c5.noise.max(), lambda x: h(x, 0)), "C5 noise")
need("experiments", "raises $r_3$ to " + rng(o.mean_r.min(), o.mean_r.max(), lambda x: h(x, 2)) + " on every German cell", "l1off German")
tidy = pd.concat([pd.read_csv(f) for f in glob.glob(R + "tidy_german_dfull_*_s?_R20.csv") if "logit" not in f])
tg = tidy[tidy.k == 3]
r = lambda arm, b: tg[(tg.arm == arm) & (tg.budget == b)].r.mean()
need("experiments", "moves from %s to %s between the default and sixteen times the default, while the corrected estimator reaches %s" % (h(r("kshap_default", "x1")), h(r("kshap_default", "x16")), h(r("kshap_l1off", "x16"), 3)), "budget flatness")
cl = sel(main, "covert_lee", "x1", "")
need("experiments", "AUC " + rng(cl.auc_plugz_instance.min(), cl.auc_plugz_instance.max()) + " on the six cells", "plug-in z AUC")
need("experiments", "mean $r_3$ " + rng(cl.mean_r.min(), cl.mean_r.max()) + " at the default", "Covert-Lee r3")
# ACS tail is a tie, German failure is not
tk = tidy_all = pd.concat([pd.read_csv(f) for f in glob.glob(R + "tidy_*_dfull_*_s?_R20.csv") if "logit" not in f])
tk = tk[(tk.arm == "kshap_default") & (tk.budget == "x1") & (tk.k == 3)]
def tail(ds):
    y = tk[tk.cell.str.startswith(ds)]
    inst = y.groupby(["cell", "inst"]).agg(r=("r", "mean"), gap=("gap", "first"), re=("r_eps10", "mean"), sg=("r_sign", "mean")).reset_index()
    u = inst[inst.r < 0.9]
    return inst, u
ia, ua = tail(acs); ig, ug = tail(ger)
need("experiments", "about one %s of that of the other instances" % {13: "thirteenth"}[round(ia[ia.r >= 0.9].gap.median() / ua.gap.median())], "gap ratio")
need("experiments", "correct in %s\\%% of their reruns" % h(100 * ua.re.mean(), 1), "ACS eps-tolerant")
need("experiments", "correct in only %s\\%% of them" % h(100 * ug.re.mean(), 0), "German eps-tolerant")
need("experiments", "recovered in %s\\%% of runs" % h(100 * ig.sg.mean(), 1), "German signs")
assert ia.sg.mean() > 0.9999
allo = main[(main.arm == "kshap_l1off") & (main.budget == "x1")]
need("discussion", "for %s\\%% of instances on every cell" % rng(100 * (1 - allo.U_delta10.max()), 100 * (1 - allo.U_delta10.min()), lambda x: h(x, 0)), "discussion l1 off")
# controls
e7 = pd.read_csv(R + "e7_controls.csv")
x7 = e7[(e7.arm == "kshap_default") & (e7.k == 3) & (e7.budget == "x1") & (e7.n_inst == 100)]
assert len(x7) == 18 and (x7.global_exact == 1.0).all()
need("experiments", "while the mean single-instance $r_3$ at the default budget is " + rng(x7.mean_instance_r.min(), x7.mean_instance_r.max()), "global vs instance")
assert e7[(e7.arm == "chance") & (e7.k == 3)].mean_instance_r.max() < 0.002
ch = e7[(e7.arm == "chance") & (e7.k == 3)].mean_instance_r
need("setup", "($%s$ for $k{=}3$ on ACS Employment, $%s$ on German Credit)" % (h(ch.max(), 4), h(ch.min(), 4)), "chance")
av = pd.read_csv(R + "avg_runs_summary.csv"); av = av[av.k == 3]
assert len(av) == 90 and set(av.R) == {2, 4}
need("experiments", "by $%s$ to $+%s$ over the 90 comparisons" % (h(av.dr_avg_minus_big.min(), 3), h(av.dr_avg_minus_big.max(), 3)), "S4 range")
need("experiments", "mean difference $%s$" % h(av.dr_avg_minus_big.mean(), 3), "S4 mean")
need("experiments", "excludes zero in %d of them" % ((av.dr_lo > 0) | (av.dr_hi < 0)).sum(), "S4 CI count")
top = av.loc[av.dr_avg_minus_big.idxmax()]
assert top.group == "german_dfull_mlp" and top.arm == "kshap_default"
ag = pd.read_csv(R + "r200_agreement.csv")
need("experiments", "in %s\\%% of the cases on average (minimum %s\\%%)" % (h(100 * ag.call_agreement.mean(), 0), h(100 * ag.call_agreement.min(), 0)), "R20 vs R200 agreement")
# Appendix A: library check
lb = pd.read_csv(R + "e0_library_summary.csv")
assert len(lb) == 12
need("appendix", "lie between $%s$ and $+%s$, %s negative and %s positive" % (h(lb.diff_r3.min(), 3), h(lb.diff_r3.max(), 3), {6: "six"}[(lb.diff_r3 < 0).sum()], {6: "six"}[(lb.diff_r3 > 0).sum()]), "E0b diffs")
assert ((lb.diff_lo <= 0) & (lb.diff_hi >= 0)).all()
need("appendix", "differs by at most %s" % h((lb.F3_library - lb.F3_reimpl).abs().max()), "E0b F3")
need("appendix", "within %s of the grid means" % h((lb.mean_r3_library - lb.mean_r3_grid_R20).abs().max(), 3), "E0b grid")
need("appendix", "is %s--%s" % (h(lb.instance_corr_r3.min()), h(lb.instance_corr_r3.max())), "E0b corr")
# Appendix B: Arrhythmia beyond d=20
ar = dc_all = pd.read_csv(R + "dcurve_summary.csv"); ar = ar[(ar.dataset == "arrhythmia") & (ar.n_seeds == 1)]
A = lambda dd, arm: ar[(ar.d == dd) & (ar.arm == arm)].iloc[0]
need("appendix", "a mean of $%s$ and $%s$ of the reruns at the shipped budget" % (h(A(40, "kshap_default").mean_r), h(A(100, "kshap_default").mean_r)), "arrhythmia default")
need("appendix", "reaches $%s$--$%s$ at the shipped budget" % (h(min(A(40, "kshap_l1off").mean_r, A(100, "kshap_l1off").mean_r)), h(max(A(40, "kshap_l1off").mean_r, A(100, "kshap_l1off").mean_r))), "arrhythmia l1 off")
need("appendix", "Permutation with 500 evaluations $%s$ and $%s$" % (h(A(40, "perm").mean_r), h(A(100, "perm").mean_r)), "arrhythmia perm")
fd = A(262, "kshap_default")
need("appendix", "the 262 attributes that vary", "d=262")
need("appendix", "a mean of $%s$ (95\\%% interval %s--%s)" % (h(fd.mean_r), h(fd.r_lo), h(fd.r_hi)), "d=279 default")
need("appendix", "with $\\ell_1$ selection off $%s$ and Permutation with 500 evaluations $%s$" % (h(A(262, "kshap_l1off").mean_r), h(A(262, "perm").mean_r)), "d=279 others")
assert A(262, "perm").mean_r < 0.9 < A(262, "kshap_l1off").mean_r
e8 = pd.read_csv(R + "e8_sampling_summary.csv"); e8 = e8[e8.setting.str.startswith("nsamples=31000")]
hw = (e8.r3_hi - e8.r3_lo) / 2
assert 0.04 <= hw.median() <= 0.06, hw.median()
# Section 5.1: Leverage SHAP
lv = t2[t2.group.str.contains("_dfull_") & ~t2.group.str.contains("logit") & (t2.k == 3)]
assert len(lv) == 18 or len(lv.group.unique()) == 6, len(lv)
need("experiments", rng(lv.mean_r.min(), lv.mean_r.max(), lambda x: h(x, 3)), "Leverage mean r3")
need("experiments", rng(100 * lv.U_delta10.min(), 100 * lv.U_delta10.max(), lambda x: h(x, 0)) + "\\% of instances below", "Leverage U")
allo = main[(main.arm == "kshap_l1off") & (main.budget == "x1")]
need("experiments", "(" + rng(allo.mean_r.min(), allo.mean_r.max(), lambda x: h(x, 3)) + ")", "l1 off r3 range")
need("experiments", "(" + rng(g.mean_r.min(), g.mean_r.max(), lambda x: h(x, 3)) + ")", "German default r3 range")
# E8
e = pd.read_csv(R + "e8_sampling_summary.csv")
S8 = e[e.method == "SamplingExplainer"]
auto = S8[S8.setting.str.startswith("nsamples=1000")]
s31 = S8[S8.setting.str.startswith("nsamples=31000")].set_index("cell")
kd = e[e.method == "kshap_default"].set_index("cell"); ko = e[e.method == "kshap_l1off"].set_index("cell")
need("experiments", "only " + rng(auto.r3.min(), auto.r3.max()) + " of the reruns", "E8 auto r3")
need("experiments", "it reaches " + rng(s31.r3.min(), s31.r3.max()), "E8 31000 r3")
gc = [c for c in s31.index if c.startswith(ger)]
dd = (ko.r3 - s31.r3)
assert (dd > 0).all() and all(s31.loc[c].r3 < kd.loc[c].r3 for c in s31.index if c.startswith(acs))
assert all(s31.loc[c].r3 > kd.loc[c].r3 for c in gc)
# yardstick
y = pd.read_csv(R + "yardstick_summary.csv"); yk = y[y.arm == "kshap_default"]
need("experiments", "(" + rng(yk.drop_duplicates("group").mean_d_rerun.min(), yk.drop_duplicates("group").mean_d_rerun.max(), lambda x: h(x, 3)) + ")", "mean rerun disagreement")
bg = yk[yk.reference == "d_bg"]
need("experiments", "strictly smaller for " + rng(100 * bg.share_rerun_lt_ref.min(), 100 * bg.share_rerun_lt_ref.max(), lambda x: h(x, 0)) + "\\% of instances", "bg share")
rt = yk[yk.reference != "d_bg"]
rt = rt[rt.mean_d_ref > 0]
need("experiments", "strictly smaller for " + rng(100 * rt.share_rerun_lt_ref.min(), 100 * rt.share_rerun_lt_ref.max(), lambda x: h(x, 0)) + "\\% of instances", "retrain share")
nc = yk.group.nunique()
assert nc == 6
# certificates
cv = pd.read_csv(R + "certificate_coverage.csv"); cv = cv[cv.group.str.contains("_dfull_")]
d1 = cv[(cv.delta == 0.1) & (cv.k == 3)]; d5 = cv[(cv.delta == 0.1) & (cv.k == 5)]
cons = ["bonf", "maxt", "shapk", "split"]
need("experiments", "at least %s of the time, with every lower confidence limit at or above %s" % (h(d1.correct_given_certified.min(), 3), h(d1.ci_lo.min(), 3)), "calibration")
need("experiments", rng(d1[d1.rule.isin(cons)].correct_given_certified.min(), d1[d1.rule.isin(cons)].correct_given_certified.max(), lambda x: h(x, 3)) + " of the certified", "conservative")
nv = d1[d1.rule == "naive"].correct_given_certified
need("experiments", "(" + rng(nv.min(), nv.max(), lambda x: h(x, 3)) + ")", "plug-in")
n5 = cv[(cv.rule == "naive") & (cv.delta == 0.2) & (cv.k == 5) & (cv.calibration == "miscalibrated")]
need("experiments", "is " + rng(n5.correct_given_certified.min(), n5.correct_given_certified.max(), lambda x: h(x, 3)) + " in " + {3: "three"}[len(n5)] + " of the six cells", "naive miscalibrated")
need("experiments", "Of the %d combinations" % len(cv) + " of rule, $\\delta$, $k$ and cell, %d are calibrated" % (cv.calibration == "calibrated").sum(), "calibration count")
c4 = d1[d1.rule.isin(cons)]; c45 = d5[d5.rule.isin(cons)]
need("experiments", "certify " + rng(100 * c4.certified_share.min(), 100 * c4.certified_share.max(), lambda x: h(x, 0)) + "\\% of runs at $k=3$ (" + rng(100 * c45.certified_share.min(), 100 * c45.certified_share.max(), lambda x: h(x, 0)) + "\\% at $k=5$)", "certified shares")
orc = pd.read_csv(R + "oracle_tightness.csv"); o4 = orc[(orc.k == 3) & (orc.delta == 0.1) & (orc.stage == "x4")]
def oc(rules): z = o4[o4.rule.isin(rules)].cert_share_oracle_ok; return z
need("experiments", "certify " + rng(100 * oc(["bonf", "maxt"]).min(), 100 * oc(["bonf", "maxt"]).max(), lambda x: h(x, 0)) + "\\% of the instances the oracle", "oracle bonf/maxt")
need("experiments", "and split-half and SHAP@k-style " + rng(100 * oc(["split", "shapk"]).min(), 100 * oc(["split", "shapk"]).max(), lambda x: h(x, 0)) + "\\%", "oracle split/shapk")
nn = o4[o4.rule == "naive"].cert_share_oracle_not_ok
need("experiments", "certifies " + rng(100 * nn.min(), 100 * nn.max(), lambda x: h(x, 0)) + "\\% of instances that the oracle would not", "naive oracle-not-ok")
cal = o4[o4.rule.isin(cons)].cert_share_oracle_ok
need("intro", "abstain on " + rng(100 * (1 - cal.max()), 100 * (1 - cal.min()), lambda x: h(x, 0)) + "\\%", "abstention")
cs = pd.read_csv(R + "cost_at_equal_reliability.csv")
ac = cs[(cs.delta == 0.1) & (cs.k == 3) & (cs.comparison == "across_estimators") & (cs.arm == "kshap_l1off") & cs.rule.isin(cons)]
assert len(ac) == 24 and (ac.fixed_pooled_correct > ac.cert_pooled_correct).all()
need("experiments", "pooled exact rate of " + rng(ac.fixed_pooled_correct.min(), ac.fixed_pooled_correct.max()) + ", above that of the certified runs (" + rng(ac.cert_pooled_correct.min(), ac.cert_pooled_correct.max()) + ")", "price")
ratio = ac.cert_mean_cost / ac.fixed_cost
need("experiments", rng(100 / ratio.max(), 100 / ratio.min(), lambda x: h(x, 0)) + "\\% of the cost (" + h(ratio.min(), 0) + "--" + h(ratio.max(), 0) + " times cheaper)", "price ratio")
need("abstract", "cost %s--%s times" % (h(ratio.min(), 0), h(ratio.max(), 0)), "price ratio")
need("intro", "cost %s--%s times" % (h(ratio.min(), 0), h(ratio.max(), 0)), "price ratio")
sm = cs[(cs.delta == 0.1) & (cs.k == 3) & (cs.comparison == "same_estimator") & (cs.rule == "bonf") & (cs.group.str.contains("ACSEmployment_dfull_lr"))]
need("experiments", "(%sk against %sk coalitions on ACS with logistic regression; in two cells" % (h(sm.cert_mean_cost.iloc[0] / 1e3, 1), h(sm.fixed_cost.iloc[0] / 1e3, 1)), "same-estimator price")
sys.exit("\n".join(["MISMATCH"] + bad)) if bad else print("all checks passed")
