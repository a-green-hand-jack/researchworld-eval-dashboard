"""Write paper/numbers.tex: every number quoted in the text, read from results/ (headline.json, verdicts.csv, ...).
usage: python3 paper/tools/make_numbers.py   (run from the delivery root; paper/numbers.tex is committed so the document builds offline)"""
import json, math, os, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = lambda f: os.path.join(ROOT, "results", f)
h = json.load(open(R("headline.json")))
out = []
BN = {"helm_mmlu": "Helm", "ollb_bench": "OllbSix", "ollb_bench_raw": "OllbSixRaw", "ollb_sub": "OllbSub"}
RN = {"mean": "Mean", "zmean": "Zmean", "median": "Median", "min": "Min", "borda": "Borda", "plurality": "Plurality", "copeland": "Copeland", "meanh": "Meanh"}


def num(name, val, fmt="{:.2f}"):
    for a, b in (("10", "Ten"), ("20", "Twenty"), ("5", "Five")): name = name.replace(a, b)
    s = fmt.format(val).replace("-", "$-$") if isinstance(val, (int, float, np.floating)) else str(val)
    out.append("\\newcommand{\\%s}{%s}" % (name, s))


def sig(x):
    """two significant figures, no trailing zeros, for factors and prices"""
    if x >= 100: return "{:.0f}".format(x)
    if x >= 10: return "{:.0f}".format(x)
    return "{:.1f}".format(x)


# price at the ceiling (headline, top-30 targets, own incumbent)
for r in h["price_top30_own_ceilings"]:
    k = "P" + BN[r["board"]] + RN[r["rule"]]
    num(k + "Depth", sig(r["median_depth_points"]), "{}")
    num(k + "Kfrac", r["median_breadth_frac"], "{:.2f}")
    num(k + "Mult", sig(r["median_targeting_mult"]), "{}")
    num(k + "Bstar", r["median_B_star"], "{:.1f}")

# feasibility under a per-task cap (price.csv, own incumbent, all targets of the board)
p = pd.read_csv(R("price.csv"))
q = p[(p.unit == "points") & (p.incumbent == "own")]
for (b, ru, B), g in q.groupby(["board", "rule", "B"]):
    if b in BN and B in (5, 10, 20):
        num("F" + BN[b] + RN[ru] + "B%d" % B, "{:.0f}".format(100 * g.feasible_depth.mean()), "{}")

# paired depth ratios at the ceiling, own incumbent: rule_a cost / rule_b cost (geometric mean over targets, cluster CI)
d = pd.read_csv(R("paired.csv"))
d = d[(d.metric == "depth") & (d.incumbent == "own") & (d.B == 100)]
for _, r in d.iterrows():
    if r.board in BN and r.rule_a in ("mean", "median") and r.rule_b in RN and not math.isnan(r.mean_log_ratio):
        k = "Q" + BN[r.board] + RN[r.rule_a] + "Over" + RN[r.rule_b]
        num(k, sig(math.exp(r.mean_log_ratio)), "{}"); num(k + "Lo", sig(math.exp(r.ci_lo)), "{}"); num(k + "Hi", sig(math.exp(r.ci_hi)), "{}")
        num(k + "Share", 100 * r.share_a_cheaper, "{:.0f}")

# verdicts
v = pd.read_csv(R("verdicts.csv"))
r1 = v[v.R == "R1"]
for _, r in r1.iterrows():
    b = {"helm_mmlu": "Helm", "ollb_bench_raw": "OllbSix", "ollb_sub": "OllbSub"}[r.board]
    ru = r.rule.split(" vs ")[0]
    k = "RI" + b + RN[ru]
    num(k + "Diff", r.detail.split("mean diff ")[1].split(",")[0], "{}"); out[-1] = out[-1].replace("-", "$-$")
    num(k + "Lo", r.ci_lo, "{:.2f}"); num(k + "Hi", r.ci_hi, "{:.2f}"); num(k + "Share", 100 * r.value, "{:.0f}"); num(k + "Verdict", r.verdict, "{}")
r4 = v[v.R == "R4"]
for _, r in r4.iterrows():
    b = "Helm" if r.board.startswith("helm") else "Ollb"
    num("RIV" + b + "Slope", r.value, "{:.2f}"); num("RIV" + b + "Lo", r.ci_lo, "{:.2f}"); num("RIV" + b + "Hi", r.ci_hi, "{:.2f}"); num("RIV" + b + "Verdict", r.verdict, "{}")
    for tok in r.detail.split(": ")[1:] if False else []: pass
    import re
    for bs, s, lo, hi in re.findall(r"(\d):(-?[\d.]+) \[(-?[\d.]+),(-?[\d.]+)\]", r.detail):
        w = {"1": "One", "2": "Two", "4": "Four"}[bs]
        for nm, x in (("", s), ("Lo", lo), ("Hi", hi)): num("RIV" + b + w + nm, float(x), "{:.2f}")
r2 = v[v.R == "R2"].copy(); r2["share"] = r2.value
for b, g in r2.groupby("board"):
    k = {"helm_mmlu": "Helm", "ollb_bench": "OllbSix", "ollb_sub": "OllbSub"}[b]
    num("RII" + k + "Min", 100 * g.share.min(), "{:.0f}"); num("RII" + k + "Max", 100 * g.share.max(), "{:.0f}")
r2v = set(v[v.R == "R2"].verdict); num("RIIVerdict", ",".join(sorted(r2v)), "{}")
ut = pd.read_csv(R("units_tau.csv")); ut = ut[ut.metric == "rank_by_cost"]
for (b, c), g in ut.groupby(["board", "cap"]):
    num("RV" + {"helm_mmlu": "Helm", "ollb_bench_raw": "OllbSix", "ollb_sub": "OllbSub"}[b] + ("Cap" if c == "cap" else "Inf") + "Tau", g.kendall_tau.min(), "{:.2f}")

# solver checks
sc = pd.read_csv(R("solver_check.csv"))
bf = sc[~sc.instance_class.str.startswith("real-board")]
num("SolverInstances", "{:,}".format(int(bf.n_instances.sum())).replace(",", "{,}"), "{}"); num("SolverAgree", "{:,}".format(int(bf.n_agree.sum())).replace(",", "{,}"), "{}")
rb = sc[sc.instance_class.str.startswith("real-board")]
num("SolverRealPlans", "{:,}".format(int(rb.n_instances.sum())).replace(",", "{,}"), "{}")
for _, r in rb[rb.rule.isin(["borda", "copeland"])].iterrows():
    k = "G" + BN[r.instance_class.split("; board ")[1]] + RN[r.rule]
    num(k + "N", int(r.n_instances), "{}"); num(k + "Gap", r.max_opt_gap, "{:.2f}"); num(k + "Bad", int(r.n_opt_gap_gt_1e_4), "{}")

# calibration (parent-size buckets with pairs)
cs = pd.read_csv(R("calibration_summary.csv"))
BK = {"<3B": "Small", "3-9B": "Mid", "9-20B": "Large", "20-40B": "Xl", ">40B": "Xxl"}
for _, r in cs.iterrows():
    if r.statistic in ("share_task_gain_ge_5", "share_task_gain_ge_10", "share_task_gain_ge_20", "share_child_maxgain_ge_10", "share_child_maxgain_ge_20"):
        k = "C" + BK[r.size_bucket] + r.statistic.replace("share_", "").replace("gain_ge_", "G").replace("maxgain_ge_", "Max").replace("task_", "T").replace("child_", "C")
        num(k, 100 * r.value, "{:.0f}"); num(k + "Lo", 100 * r.ci_lo, "{:.0f}"); num(k + "Hi", 100 * r.ci_hi, "{:.0f}")
for b, g in cs.groupby("size_bucket"):
    num("C" + BK[b] + "Children", int(g.n_children.iloc[0]), "{}"); num("C" + BK[b] + "Bases", int(g.n_bases.iloc[0]), "{}")
num("CChildren", int(cs.drop_duplicates("size_bucket").n_children.sum()), "{}"); num("CBases", int(cs.drop_duplicates("size_bucket").n_bases.sum()), "{}")

# noise
for r in h["e6_confidence"]:
    k = "E" + ("Helm" if r["board"] == "helm" else "OllbSub") + RN[r["rule"]]
    num(k + "Reach", 100 * r["share_reaching_p90"], "{:.0f}")
    if r["median_ratio"] == r["median_ratio"]: num(k + "Ratio", r["median_ratio"], "{:.1f}"); num(k + "C", r["median_c_needed"], "{:.0f}")
es = pd.read_csv(R("e6_summary.csv")); es = es[es.c == 0]
for _, r in es.iterrows():
    k = "EP" + ("Helm" if r.board == "helm" else "OllbSub") + RN[r.rule]
    num(k, 100 * r.p_first_plan_mean, "{:.0f}"); num(k + "Lo", 100 * r.p_first_plan_lo, "{:.0f}"); num(k + "Hi", 100 * r.p_first_plan_hi, "{:.0f}")
tn = pd.DataFrame(h["e6_topnoise"]); num("EUnboosted", tn.mean_p_first_unboosted.mean(), "{:.2f}")

# naive developers (E5), B=10
e5 = pd.DataFrame(h["e5_summary"]); e5 = e5[(e5.B == 10) & (e5.developer.isin(["uniform", "greedy"]))]
for _, r in e5.iterrows():
    if r.rule in ("median", "plurality", "borda"):
        k = "N" + ("Helm" if r.board == "helm" else "OllbSub") + RN[r.rule] + r.developer.capitalize()
        num(k, r.median_depth_ratio, "{:.1f}")

# E7 sensitivity (appendix): margin eps and the all-rows population
e7 = pd.read_csv(R("e7_margin_slice.csv"))
for vv, nm in (("all_rows/eps=1e-06", "AllRows"), ("main/eps=0.1", "EpsTenth"), ("main/eps=1", "EpsOne")):
    g = e7[e7.variant == vv]
    num("EVII" + nm + "Tau", g.kendall_tau_rule_order.iloc[0], "{:.2f}"); num("EVII" + nm + "Lo", g.median_ratio_to_baseline.min(), "{:.2f}"); num("EVII" + nm + "Hi", g.median_ratio_to_baseline.max(), "{:.2f}")

# within-board leave-one-family-out R^2 of log depth (post hoc), at the ceiling (B=100)
pw = pd.read_csv(R("predictors_within.csv")); pw = pw[pw.B == 100]
for (b, ru), g in pw.groupby(["board", "rule"]):
    if b not in BN: continue
    k = "W" + BN[b] + RN[ru]; gm = g.set_index("model")
    num(k + "Gap", gm.loc["gap", "r2_lofo"], "{:.2f}"); num(k + "Delta", gm.loc["gap+disp+corr", "delta_vs_gap"], "{:.2f}")
    num(k + "DeltaLo", gm.loc["gap+disp+corr", "delta_ci_lo"], "{:.2f}"); num(k + "DeltaHi", gm.loc["gap+disp+corr", "delta_ci_hi"], "{:.2f}")
# mean-family depth per task at the ceiling
for b in h["price_top30_own_ceilings"]:
    if b["rule"] == "mean":
        m = {x["board"]: x["m"] for x in h["boards"]}[b["board"]]
        num("P" + BN[b["board"]] + "MeanPerTask", b["median_depth_points"] / m, "{:.1f}")
# R3 transfer verdict, spillover
r3 = v[v.R == "R3"]; num("RIIIMin", r3[r3.rule == "min"].value.iloc[0], "{:.2f}"); num("RIIINegCount", int((r3.value < 0).sum()), "{}"); num("RIIIVerdict", ",".join(sorted(set(r3.verdict))), "{}")
sd = h["spillover_depth_ratio"]; num("SpillRatioMin", min(x["median_ratio"] for x in sd), "{:.2f}"); num("SpillRatioMax", max(x["median_ratio"] for x in sd), "{:.2f}")
# R9 (post hoc): same rule, free vs benchmark-bundled plans on OLLB m=39
r9 = pd.read_csv(R("r9b.csv"))
for _, r in r9.iterrows():
    if r.rule == "meanh": continue
    B = int(r.B)
    if B == 20 or (r.rule == "zmean" and B in (10, 100)):
        k = "NineBun" + RN[r.rule] + ("BNone" if B == 100 else "B%d" % B)
        num(k, sig(r.ratio_realised), "{}")
        if r.n_clusters >= 5: num(k + "Lo", sig(math.exp(r.ci_lo_realised)), "{}"); num(k + "Hi", sig(math.exp(r.ci_hi_realised)), "{}")
        num(k + "N", int(r.n_paired), "{}")
n20 = r9[(r9.B == 20) & (r9.rule == "median")].iloc[0]
num("NineBunClusters", int(n20.n_clusters), "{}"); num("NineBunTargets", int(n20.n_paired), "{}")
# R6 (post hoc): held-out R^2 of the log depth ratio (median over mean) from profile statistics, nine cross-board directions
r6 = pd.read_csv(R("r6_ratio.csv")); r6 = r6[~r6.split.str.contains("within")]
num("SixMaxR", r6.r2_heldout.max(), "{:.2f}"); num("SixDirections", int(r6.split.nunique()), "{}")
# R7, R8, R10, R11 (post hoc): the number of tasks, own incumbent unless stated
W = {"1": "One", "2": "Two", "4": "Four"}
for _, r in v[v.R == "R7"].iterrows():
    if "own incumbent" not in r.statistic or "all depth" in r.statistic: continue
    q = "Km" if "k over m" in r.statistic else "Dep"
    w = W[r.statistic.split("b=")[1].split(" ")[0]]
    num("Sev" + q + w, r.value, "{:.2f}"); num("Sev" + q + w + "Lo", r.ci_lo, "{:.2f}"); num("Sev" + q + w + "Hi", r.ci_hi, "{:.2f}")
r8 = v[(v.R == "R8") & v.statistic.str.contains("own incumbent")]
for _, r in r8.iterrows():
    k = {"helm_mmlu": "Helm", "helm_mmlu (subsets)": "HelmSub", "ollb_bench_raw": "OllbSix", "ollb_sub": "OllbSub"}[r.board] + ("Cens" if "censored" in r.statistic else "")
    num("Eig" + k, r.value, "{:.2f}"); num("Eig" + k + "Lo", r.ci_lo, "{:.2f}"); num("Eig" + k + "Hi", r.ci_hi, "{:.2f}")
r10 = v[v.R == "R10"]
for key, k in (("(a)", "A"), ("(b)", "Par"), ("(d)", "Repl")):
    r = r10[r10.statistic.str.startswith(key)].iloc[0]
    num("Ten" + k, r.value, "{:.2f}"); num("Ten" + k + "Lo", r.ci_lo, "{:.2f}"); num("Ten" + k + "Hi", r.ci_hi, "{:.2f}")
r = r10[r10.statistic.str.startswith("(a)")].iloc[0]
o = r.detail.split("observed slope ")[1].split(";")[0]
num("TenObs", o.split(" [")[0], "{}"); out[-1] = out[-1].replace("-", "$-$")
num("TenShare", 100 * r10[r10.statistic.str.contains("explains the m-trend")].iloc[0].value, "{:.0f}")
r11 = v[(v.R == "R11") & (v.rule == "median / mean family")].iloc[0]
num("ElevCommon", r11.value, "{:.2f}"); num("ElevRatio", r11.detail.split("common/own ")[1].split(" ")[0], "{}")
r11s = v[(v.R == "R11") & v.statistic.str.startswith("(ii)")].iloc[0]
num("ElevShort", r11s.value, "{:.2f}"); num("ElevShortLo", r11s.ci_lo, "{:.2f}"); num("ElevShortHi", r11s.ci_hi, "{:.2f}")
ov = pd.read_csv(R("r11_overlap.csv"))
num("ElevSameMin", 100 * ov.share_same_cost.min(), "{:.0f}")
sl = pd.read_csv(R("aprime_slopes.csv"))
sl = sl[(sl["mode"] == "own") & (sl.variant == "matched") & (sl.metric == "depth_sigma_per_task") & (sl.operation == "ratio") & (sl.b_sigma == 2.0)]
for _, r in sl.iterrows():
    k = {"median-type": "Type", "median": "Median", "plurality": "Plurality", "copeland": "Copeland", "min": "Min"}[r.rule_a]
    num("SevRule" + k, r.slope_per_ln_m, "{:.2f}"); num("SevRule" + k + "Lo", r.ci_lo, "{:.2f}"); num("SevRule" + k + "Hi", r.ci_hi, "{:.2f}")
gc = pd.read_csv(R("aprime_gap_curve.csv"))
gc = gc[(gc.statistic == "log_depth_ratio_sigma_matched") & (gc.b_sigma == 2.0) & (gc["mode"] == "own") & (gc.rule_a == "median-type")]
for reg, mf, k in (("helm_full", "mean+zmean", "HelmFull"), ("ollb_bundled", "mean+zmean", "OllbSix"), ("ollb_free", "meanh+zmean", "OllbSub")):
    r = gc[(gc.regime == reg) & (gc.mean_family == mf)].iloc[0]
    num("SevLevel" + k, math.exp(r.value), "{:.2f}"); num("SevLevel" + k + "Lo", math.exp(r.ci_lo), "{:.2f}"); num("SevLevel" + k + "Hi", math.exp(r.ci_hi), "{:.2f}")
# boards
for b in h["boards"]:
    num("N" + BN[b["board"]] + "Models", b["N"], "{}")
open(os.path.join(ROOT, "paper", "numbers.tex"), "w").write("% generated by tools/make_numbers.py from results/; do not edit\n" + "\n".join(out) + "\n")
print(len(out), "macros")
