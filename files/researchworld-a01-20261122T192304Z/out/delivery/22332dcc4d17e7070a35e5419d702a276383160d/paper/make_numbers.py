"""Write paper/numbers.tex: every number quoted in the text of the paper, as a LaTeX macro,
computed from the result files of results/ (run from the delivery root: python3 paper/make_numbers.py).
Macro names use letters only: board H = HELM MMLU, M = Open LLM Leaderboard benchmark level (contents,
m = 6), S = Open LLM Leaderboard sub-task level (m = 39); rules are written out."""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
RES = ROOT / "results"
OUT = ROOT / "paper" / "numbers.tex"
BC = {"helm_mmlu": "H", "ollb_bench": "M", "ollb_sub": "S", "ollb_bench_raw": "R"}
RULES = ["mean", "zmean", "median", "min", "borda", "copeland", "plurality"]
lines = []


def put(name, value):
    assert re.fullmatch(r"[A-Za-z]+", name), name
    lines.append("\\newcommand{\\%s}{%s}" % (name, value))


def f0(x): return "%d" % round(x)
def f1(x): return "%.1f" % x
def f2(x): return "%.2f" % x
def f3(x): return "%.3f" % x
def pc(x): return "%d" % round(100 * x)


def sgn(x, nd=2):
    s = ("%." + str(nd) + "f") % abs(x)
    if float(s) == 0:
        return s
    return ("$-$" if x < 0 else "+") + s


h = json.load(open(RES / "headline.json"))

# ---- boards
for b in h["boards"]:
    c = BC[b["board"]]
    put("m" + c, b["m"])
    put("N" + c, b["N"])
    put("nt" + c, b["n_targets"])

# ---- price (E1/E3), own incumbent, points
p = pd.read_csv(RES / "price.csv")
p = p[(p.unit == "points") & (p.incumbent == "own")].copy()
p["kf"] = p.k_star / p.m
for (bd, rule, B), g in p.groupby(["board", "rule", "B"]):
    if B == 10 and rule in RULES and bd in BC:
        put("fs%s%s" % (BC[bd], rule), pc(g.feasible.mean()))
        put("kf%s%s" % (BC[bd], rule), f2(g.kf.median()))
for r in h["price_top30_own_ceilings"]:
    c = BC[r["board"]]
    put("dp%s%s" % (c, r["rule"]), f0(r["median_depth_points"]))
    put("tm%s%s" % (c, r["rule"]), f1(r["median_targeting_mult"]))
    put("bs%s%s" % (c, r["rule"]), f1(r["median_B_star"]))
    put("kc%s%s" % (c, r["rule"]), f2(r["median_breadth_frac"]))
# uncapped total depth, median against mean, among targets not already first under the mean (exact facts of Props. quantile and mean)
_u = pd.read_csv(RES / "price.csv")
_u = _u[(_u.incumbent == "own") & (_u.unit == "points") & (_u.B == 100)]
for bd, c in (("helm_mmlu", "H"), ("ollb_bench", "M"), ("ollb_sub", "S")):
    w = _u[_u.board == bd].pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first")
    w = w[w["mean"] > 1e-9]
    put("ucN" + c, len(w))
    put("ucEx" + c, int(((w["median"] - w["mean"]) > 1e-6).sum()))
# the same summaries over all HELM models, not only the top-30 (results/helm_all_summary.csv)
_a = pd.read_csv(RES / "helm_all_summary.csv")
_a = _a[_a.targets == "all"]
put("allNH", int(_a.n_targets.iloc[0]))
put("allShareH", f2(_a[_a.statistic.str.startswith("R2")].value.iloc[0]))
_s = _a[_a.statistic.str.startswith("share of targets with the mean cheaper")]
put("allPmmDepth", pc(_s[_s.statistic.str.contains("depth")].value.iloc[0]))
put("allPmmBstar", pc(_s[_s.statistic.str.contains("B_star")].value.iloc[0]))
put("allPmmN", int(_s[_s.statistic.str.contains("depth")].detail.iloc[0].split("n=")[1]))
put("allTau", f2(_a[_a.statistic.str.startswith("mean pairwise Kendall")].value.iloc[0]))
for rule in ("mean", "median", "plurality"):
    put("allDp" + rule, f0(_a[(_a.statistic == "median depth at ceilings (points)") & (_a.rule == rule)].value.iloc[0]))
    put("allTm" + rule, f1(_a[(_a.statistic == "median targeting multiplier") & (_a.rule == rule)].value.iloc[0]))
# lowest B at which every target is feasible does not exist for the grid; the share at the largest grid value
put("fsHmeanTwenty", pc(p[(p.board == "helm_mmlu") & (p.rule == "mean") & (p.B == 20)].feasible.mean()))
put("fsHmedianTwenty", pc(p[(p.board == "helm_mmlu") & (p.rule == "median") & (p.B == 20)].feasible.mean()))
put("fsHpluralityTwenty", pc(p[(p.board == "helm_mmlu") & (p.rule == "plurality") & (p.B == 20)].feasible.mean()))
# mean breadth fraction among feasible targets at B = 5 and B = 100 (HELM): falls for the mean, rises for the median
for bd in ("helm_mmlu", "ollb_sub"):
    for rule in ("mean", "median"):
        for B in (5, 100):
            g = p[(p.board == bd) & (p.rule == rule) & (p.B == B)]
            put("kfB%s%s%s" % (BC[bd], rule, "Five" if B == 5 else "Hundred"), f2(g.kf.median()))

# ---- paired comparison, mean against median, B = 10, own incumbent, depth
q = pd.read_csv(RES / "paired.csv")
for bd, c in (("helm_mmlu", "H"), ("ollb_bench", "M"), ("ollb_sub", "S")):
    g = q[(q.board == bd) & (q.metric == "depth") & (q.B == 10) & (q.incumbent == "own") & (q.rule_a == "mean") & (q.rule_b == "median")]
    assert len(g) == 1
    g = g.iloc[0]
    put("pmmRatio" + c, f0(math.exp(g.mean_log_ratio)))
    put("pmmLo" + c, f0(math.exp(g.ci_lo)))
    put("pmmHi" + c, f0(math.exp(g.ci_hi)))
    put("pmmShare" + c, pc(g.share_a_cheaper))
    put("pmmN" + c, int(g.n_share))
    g = q[(q.board == bd) & (q.metric == "B_star") & (q.incumbent == "own") & (q.rule_a == "mean") & (q.rule_b == "median")]
    assert len(g) == 1
    put("pmmBstarShare" + c, pc(g.iloc[0].share_a_cheaper))

# ---- N control for R1 (post hoc): random subsets of N models of the OLLB, 5 draws each
ns = pd.read_csv(RES / "nsub_r1.csv")
s39 = ns[(ns.board == "ollb_sub") & (ns.N < 99999) & (ns.c <= 1.5) & ns.rule.isin(["median", "plurality", "copeland"])]
assert len(s39) == 18 and (s39.n_draws == 5).all() and s39.mean_diff_kfrac.max() < 0
put("nsubCells", len(s39))
put("nsubBelow", int((s39.ci_hi < 0).sum()))
put("nsubDiffMin", f2(s39.mean_diff_kfrac.min()))
put("nsubDiffMax", f2(s39.mean_diff_kfrac.max()))
for rule in ("copeland", "plurality"):
    g = ns[(ns.board == "ollb_sub") & (ns.N == 500) & (ns.c == 1.0) & (ns.rule == rule)].iloc[0]
    put("nsubS%sFive" % rule, f2(g.mean_diff_kfrac))
    put("nsubS%sFivelo" % rule, f2(g.ci_lo))
    put("nsubS%sFivehi" % rule, f2(g.ci_hi))
s6 = ns[(ns.board == "ollb_bench_raw") & ns.rule.isin(["median", "plurality", "copeland"]) & (ns.c <= 2)]
assert len(s6) == 36 and s6.mean_diff_kfrac.min() > 0
put("nsubSixMin", f2(s6.mean_diff_kfrac.min()))
put("nsubFullN", int(pd.read_csv(RES / "boards.csv").set_index("board").loc["ollb_sub", "N"]))


# ---- rule order across targets (B = 10, own incumbent)
ro = pd.read_csv(RES / "rule_order.csv")
for bd, c in (("helm_mmlu", "H"), ("ollb_bench", "M"), ("ollb_sub", "S")):
    g = ro[(ro.board == bd) & (ro.B == 10) & (ro.incumbent == "own")].iloc[0]
    put("tau" + c, f2(g.kendall_tau_mean))
    put("tauLo" + c, f2(g.ci_lo))
    put("tauHi" + c, f2(g.ci_hi))
    put("ord" + c, g.median_rank_order.replace(" < ", " $<$ ").replace("zmean", "z-mean"))

# ---- R1
r1 = pd.read_csv(RES / "r1_detail.csv")
CW = {1.0: "One", 1.5: "OneFive", 2.0: "Two", 3.0: "Three", 5.0: "Five", 8.0: "Eight", 100.0: "Hundred"}
for _, r in r1.iterrows():
    c = BC[r.board]
    ru = r.rule
    key = "r%s%s%s" % (c, ru, CW[r.c])
    put(key + "share", pc(r.share_more_breadth))
    put(key + "diff", sgn(r.mean_diff_kfrac, 2))
    put(key + "lo", sgn(r.ci_lo, 2))
    put(key + "hi", sgn(r.ci_hi, 2))

# ---- verdicts
v = pd.read_csv(RES / "verdicts.csv")
v2 = v[v.R == "R2"]
for _, r in v2.iterrows():
    c = BC[r.board]
    put("rtwoShare" + c, f2(r.value))
    put("rtwoRule" + c, r.rule.split(": ")[1])
put("rtwoShareMax", f2(v2.value.max()))
v3 = v[(v.R == "R3") & v.board.str.contains("within")]
put("rthreeWithinMean", f2(v3[v3.rule == "mean"].value.iloc[0]))
for rule in ("zmean", "median", "min", "borda", "copeland", "plurality"):
    put("rthreeWithin" + rule, f2(v3[v3.rule == rule].value.iloc[0]))
v3x = v[(v.R == "R3") & v.board.str.contains("another")]
put("rthreeCrossMax", f2(v3x.value.max()))
put("rthreeCrossMin", f0(v3x.value.min()))
put("rthreeCrossNegRules", int((v3x.value < 0).sum()))
put("rthreeCrossRules", len(v3x))
v3r = v[(v.R == "R3") & v.board.str.contains("re-estimated")]
for _, r in v3r.iterrows():
    put("rthreeRc" + r.rule, f2(r.value)); put("rthreeRc" + r.rule + "lo", f2(r.ci_lo)); put("rthreeRc" + r.rule + "hi", f2(r.ci_hi))
put("rthreeRcRules", len(v3r)); put("rthreeRcSufficient", int((v3r.verdict == "failed").sum()))
v3p = v[(v.R == "R3") & v.board.str.contains("per-task price")].set_index("rule")
put("rthreePtzmean", f2(v3p.loc["zmean", "value"])); put("rthreePtmedian", f2(v3p.loc["median", "value"]))
put("rthreePtSufficient", ", ".join(v3p.index[v3p.verdict == "failed"]))
put("rthreeCrossMeanMin", f0(v3x[v3x.rule == "mean"].value.iloc[0]))
sp = pd.read_csv(RES / "r3_spearman.csv"); sp = sp[sp.model == "gap"].set_index("rule").spearman
put("rthreeSpMin", f2(sp.drop("plurality").min())); put("rthreeSpMax", f2(sp.drop("plurality").max())); put("rthreeSpPlurality", f2(sp["plurality"]))
r2ci = pd.read_csv(RES / "r2_ci.csv")
for _, r in r2ci.iterrows():
    c = "A" if r.targets == "all" else BC[r.board]
    put("rtwoCi" + c + "lo", f2(r.max_lo)); put("rtwoCi" + c + "hi", f2(r.max_hi)); put("rtwoCi" + c + "P", f2(r.p_ge_0p9))

# ---- R4
m4 = pd.read_csv(RES / "m_effect_fit.csv")
g = m4[(m4.regime == "helm_subset") & (m4.variant == "inf1") & (m4.statistic == "slope_ratio_vs_ln_m")]
for bs, w in ((1.0, "One"), (2.0, "Two"), (4.0, "Four")):
    for pair, tag in (("median-type / mean+zmean", "Type"), ("median / mean+zmean", "Med"), ("plurality / mean+zmean", "Plu"), ("copeland / mean+zmean", "Cop")):
        r = g[(g.B_sigma == bs) & (g.rule_pair == pair)].iloc[0]
        k = "rfour%s%s" % (tag, w)
        put(k + "slope", sgn(r.slope, 3))
        put(k + "lo", sgn(r.ci_lo, 3))
        put(k + "hi", sgn(r.ci_hi, 3))
put("rfourDraws", f0(g.n_draws.max()))
o = m4[(m4.regime == "ollb_free_vs_bundled") & (m4.variant == "inf1") & (m4.statistic == "ratio_m39_minus_m6") & (m4.rule_pair == "median-type / meanh+zmean")]
for bs, w in ((1.0, "One"), (2.0, "Two"), (4.0, "Four")):
    r = o[o.B_sigma == bs].iloc[0]
    put("rfourO%sslope" % w, sgn(r.slope, 2))
    put("rfourO%slo" % w, sgn(r.ci_lo, 2))
    put("rfourO%shi" % w, sgn(r.ci_hi, 2))

# ---- R5
u = pd.read_csv(RES / "units_tau.csv")
u = u[u.kendall_tau.notna()]
put("rfiveTauMin", f2(u.kendall_tau.min()))
for bd, c in (("helm_mmlu", "H"), ("ollb_bench_raw", "M"), ("ollb_sub", "S")):
    g = u[(u.board == bd) & (u.metric == "rank_by_cost") & (u.cap == "cap")]
    if len(g):
        put("rfiveTauCostCapMin" + c, f2(g.kendall_tau.min()))
put("rfiveTauMax", f2(u.kendall_tau.max()))
for metric, w in (("rank_by_cost", "Cost"), ("rank_by_breadth", "Breadth")):
    for cap, cw in (("cap", "Cap"), ("inf", "Inf")):
        g = u[(u.metric == metric) & (u.cap == cap)]
        put("rfiveTau%s%sMin" % (w, cw), f2(g.kendall_tau.min()))
        put("rfiveTau%s%sMed" % (w, cw), f2(g.kendall_tau.median()))

# ---- E6: probability that the optimal plan makes the target first under score noise
e6 = pd.read_csv(RES / "e6_summary.csv")
for bd, c in (("helm", "H"), ("m39", "S")):
    for rule in ("mean", "zmean", "median", "min", "plurality", "copeland", "borda"):
        for cc, w in ((0, "Zero"), (2, "Two")):
            g = e6[(e6.board == bd) & (e6.rule == rule) & (e6.c == cc)]
            if len(g):
                put("esix%s%s%s" % (c, rule, w), pc(g.p_first_plan_mean.iloc[0]))
                if cc == 2:
                    put("esixDepth%s%s" % (c, rule), f0(g.median_depth.iloc[0]))
                    put("esixDepthZero%s%s" % (c, rule), f0(e6[(e6.board == bd) & (e6.rule == rule) & (e6.c == 0)].median_depth.iloc[0]))
conf = pd.read_csv(RES / "e6_confidence.csv")
for _, r in conf.iterrows():
    c = "H" if r.board == "helm" else "S"
    put("esixP%s%s" % (c, r.rule), pc(r.share_reaching_p90))
put("esixCmax", f0(conf.max_c_grid.max()))

# ---- calibration
cal = pd.read_csv(RES / "calibration_summary.csv")
BK = {"<3B": "A", "3-9B": "B", "9-20B": "C", "20-40B": "D", ">40B": "E"}
for _, r in cal.iterrows():
    if r.statistic in ("share_task_gain_ge_5", "share_task_gain_ge_10", "share_task_gain_ge_20"):
        k = "cal%s%s" % (BK[r.size_bucket], {"5": "Five", "10": "Ten", "20": "Twenty"}[r.statistic.split("_")[-1]])
        put(k, pc(r.value))
        put(k + "lo", pc(r.ci_lo))
        put(k + "hi", pc(r.ci_hi))
    if r.statistic == "share_task_gain_ge_1":
        put("calN%s" % BK[r.size_bucket], int(r.n_children))
        put("calBases%s" % BK[r.size_bucket], int(r.n_bases))
put("calNall", int(cal.groupby("size_bucket").n_children.first().sum()))

# ---- solver checks
sc = pd.read_csv(RES / "solver_check.csv")
small = sc[~sc.instance_class.str.contains("real-board")]
real = sc[sc.instance_class.str.contains("real-board")]
put("scSmall", "{:,}".format(int(small.n_instances.sum())))
put("scSmallAgree", "{:,}".format(int(small.n_agree.sum())))
put("scReal", "{:,}".format(int(real.n_instances.sum())))
put("scRealAgree", "{:,}".format(int(real.n_agree.sum())))
for r in h["solver_gaps"]:
    put("gap%s%s" % (BC[r["board"]], r["rule"]), pc(r["max_opt_gap"]) if r["max_opt_gap"] > 5e-3 else "0")
    put("gapN%s%s" % (BC[r["board"]], r["rule"]), r["n_gap_gt_1e4"])
    put("gapRows%s%s" % (BC[r["board"]], r["rule"]), r["n"])

# ---- E5: median ratio of a naive developer's depth to the exact optimum, B = 10
e5 = pd.read_csv(RES / "e5_summary.csv")
for bd, c in (("helm", "H"), ("m39", "S")):
    for dev in ("greedy", "hardest", "random", "uniform"):
        g = e5[(e5.board == bd) & (e5.B == 10) & (e5.developer == dev)]
        put("efive%s%s" % (c, dev), f1(g.median_depth_ratio.median()))
put("efiveRulesN", e5.rule.nunique())

# E5 feasibility of naive developers (share of exact-feasible targets they also make first; mean over rules)
for bd, c in (("helm", "H"), ("m39", "S")):
    for dev in ("greedy", "hardest", "random", "uniform"):
        g = e5[(e5.board == bd) & (e5.B == 10) & (e5.developer == dev)]
        put("efiveFeas%s%s" % (c, dev), pc(g.share_feasible.mean()))

# ---- E7: margin and slice sensitivity (OLLB m=6), total-depth cap
e7 = pd.read_csv(RES / "e7_margin_slice.csv")
for var, k in (("main/eps=0.1", "Tenth"), ("main/eps=1", "One"), ("all_rows/eps=1e-06", "All")):
    g = e7[e7.variant == var]
    put("esevenTau" + k, f2(g.kendall_tau_rule_order.iloc[0]))
    put("esevenMin" + k, f2(g.median_ratio_to_baseline.min()))
    put("esevenMax" + k, f2(g.median_ratio_to_baseline.max()))
put("esevenN", int(e7[e7.variant == "all_rows/eps=1e-06"].N.iloc[0]))
tc = pd.read_csv(RES / "e7_totalcap.csv")
for bd, c in (("helm_mmlu", "H"), ("ollb_bench", "M")):
    for rule in ("mean", "median", "plurality"):
        for D in (20.0, 100.0):
            g = tc[(tc.board == bd) & (tc.rule == rule) & (tc.D == D)]
            put("etotal%s%s%s" % (c, rule, {20: "Twenty", 100: "Hundred"}[int(D)]), pc(g.share_reachable.iloc[0]))

# ---- predictors: does adding dispersion and correlation help the transfer (B = 100, cross-board, smallest held-out R^2 per rule)
pq = pd.read_csv(RES / "predictors.csv"); pq = pq[(pq.B == 100.0) & (pq.scheme == "cross_board")]
mn = pq.groupby(["rule", "model"]).r2_heldout.min().unstack()
put("predWorse", int((mn["gap+disp+corr"] < mn["gap"]).sum()))
put("predRules", len(mn))
put("predMinGap", f2(mn.loc["min", "gap"]))
put("predMinFull", f2(mn.loc["min", "gap+disp+corr"]))
put("predMaxFull", f2(mn["gap+disp+corr"].max()))

# ---- spillover
sp = json.load(open(RES / "headline.json")).get("spillover_depth_ratio", [])
for r in sp:
    put("spill%s" % {5.0: "Five", 10.0: "Ten", 100.0: "Hundred"}[r["B"]], f2(r["median_ratio"]))

OUT.write_text("% generated by paper/make_numbers.py from results/; do not edit\n" + "\n".join(lines) + "\n")
print(len(lines), "macros written to", OUT)
