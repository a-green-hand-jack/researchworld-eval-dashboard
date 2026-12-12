"""Verdicts on the pre-registered tests R1-R5 (thresholds of the Brief, rev 3) and headline.json.
usage: verdicts.py TABLES_DIR RAWDIR   reads TABLES_DIR/{price,m_effect_fit,units,units_tau,predictors}.csv and RAWDIR/r1_*.csv; writes TABLES_DIR/verdicts.csv, r1_detail.csv and headline.json.
R1 supported: p >= 80% of targets need strictly more breadth fraction k/m than the mean family at b = median B* of the mean family (sigma units of the board's granularity) AND the paired-difference CI
(cluster bootstrap by target family and by incumbent) excludes 0; partial: 60% <= p < 80% with CI excluding 0; failed otherwise.  An infeasible plan counts as breadth fraction 1 (lower bound).
R2 failed-to-find-dominance ('supported' = no dominance) iff no rule has the lowest depth for >= 90% of targets on every board.
R3 (gap sufficiency): per rule, held-out R^2 of the gap-only model; 'supported' iff the CI lower bound >= 0.9 (gap alone explains >= 90% held out, predictors empty) on both transfer directions;
  here that is the *refutation* threshold, so verdict 'failed' means the predictors are not empty.
R4 (m effect): HELM subset slope CI over ln m excludes 0 and is positive at the primary budget b=2 sigma (supported if also positive at 1 and 4 sigma, partial otherwise), failed if the primary CI includes 0 or is negative.
R5: direction of the median-type vs mean-type price identical in all four units and min Kendall tau >= 0.5: supported; identical direction, tau < 0.5: partial; direction flips: failed (unit-dependent)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
import numpy as np, pandas as pd
from stats import cluster_mean_ci
from lbprice.boards import load_helm, load_ollb, ollb_family
T, RAW = sys.argv[1], sys.argv[2]
NB = int(os.environ.get("NBOOT", 2000))
MEDT = ["median", "plurality", "copeland"]
BOARD = {"helm": "helm_mmlu", "m6raw": "ollb_bench_raw", "m39": "ollb_sub"}
rows = []


from families import fam_map


def verdict_r1(p, d):
    if p >= 0.8 and d[1] > 0: return "supported"
    if p >= 0.6 and d[1] > 0: return "partial"
    return "failed"


# ---- R1 (sigma units, b = c * median B* of the mean family)
from r1lib import r1_detail
r1all = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r1_*.csv"))]) if glob.glob(f"{RAW}/r1_*.csv") else pd.DataFrame(columns=["board"])
detail = r1_detail(r1all, NB, BOARD)
d1 = pd.DataFrame(detail)
if len(d1):
    d1.to_csv(f"{T}/r1_detail.csv", index=False)
    for (board, rule), g in d1[(d1.c == 1.0)].groupby(["board", "rule"]):
        g = g.iloc[0]
        if rule not in MEDT: continue
        rows.append(dict(R="R1", board=board, rule=f"{rule} vs {g.reference}", statistic="share of targets needing more breadth fraction (b = median B* of mean family); paired diff in k/m",
                         value=g.share_more_breadth, ci_lo=g.ci_lo, ci_hi=g.ci_hi, threshold=">=0.8 and CI>0 (supported); 0.6-0.8 (partial)", verdict=verdict_r1(g.share_more_breadth, (g.ci_lo, g.ci_lo)), detail=f"mean diff {g.mean_diff_kfrac:.3f}, n={g.n_targets}, clusters={g.n_clusters}"))

# ---- R2 no dominance (E1 prices in points)
pr = pd.read_csv(f"{T}/price.csv") if os.path.exists(f"{T}/price.csv") else None
if pr is not None:
    for (board, inc, B), g in pr[(pr.init_rank <= 30)].groupby(["board", "incumbent", "B"]):
        W = g.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").replace(np.nan, np.inf)
        W = W[(W > 0).any(axis=1)]
        mn = W.min(axis=1); share = {r: float(((W[r] <= mn + 1e-9) & (W[r] < np.inf)).mean()) for r in W}
        top = max(share, key=share.get)
        rows.append(dict(R="R2", board=board, rule=f"lowest-depth rule: {top}", statistic=f"largest share of targets at which one rule has the lowest depth ({inc}, B={B:g} points)", value=share[top], ci_lo=np.nan, ci_hi=np.nan,
                         threshold=">=0.9 on every board (dominance)", verdict="failed" if share[top] >= 0.9 else "supported", detail="verdict 'supported' = no dominance; ties count for every tied rule"))

# ---- R3 / E4
if os.path.exists(f"{T}/predictors.csv"):
    q = pd.read_csv(f"{T}/predictors.csv"); q = q[(q.B == 100.0) & (q.model == "gap")]
    for rule, g in q.groupby("rule"):
        lo = g.ci_lo.min(); v = g.r2_heldout.min()
        rows.append(dict(R="R3", board="; ".join(f"{a}->{b}" for a, b in zip(g.fit_board, g.test_board)), rule=rule, statistic="held-out R^2 of log price on log gap (B=ceilings)", value=v, ci_lo=lo, ci_hi=g.ci_hi.max(),
                         threshold="R^2>=0.9 (gap sufficient)", verdict="failed" if lo >= 0.9 else "supported", detail="verdict 'failed' = gap alone explains >=90% (predictor contribution empty); 'supported' = gap not sufficient"))

# ---- R3 within board (leave-one-family-out; the cross-board version above is dominated by scale mismatch between boards)
if os.path.exists(f"{T}/predictors_within.csv"):
    w = pd.read_csv(f"{T}/predictors_within.csv")
    for (board, rule, B), g in w.groupby(["board", "rule", "B"]):
        g = g.set_index("model"); a, x = g.loc["gap"], g.loc["gap+disp+corr"]
        v = "failed" if a.ci_lo >= 0.9 else ("supported" if x.delta_ci_lo > 0 else "partial")
        rows.append(dict(R="R3-within", board=board, rule=rule, statistic=f"leave-one-family-out R^2 of log price on log gap (B={B:g} points)", value=a.r2_lofo, ci_lo=a.ci_lo, ci_hi=a.ci_hi,
                         threshold="CI lower bound >= 0.9 (gap sufficient); else supported if gap+disp+corr adds (delta CI lower > 0), partial if not",
                         verdict=v, detail=f"gap+disp+corr: R^2 {x.r2_lofo:.3f}, delta vs gap {x.delta_vs_gap:.3f} [{x.delta_ci_lo:.3f}, {x.delta_ci_hi:.3f}]; rank-only R^2 {g.loc['rank'].r2_lofo:.3f}; n={int(a.n)}, clusters={int(a.n_clusters)}; "
                                f"'failed' = gap sufficient, 'supported' = gap insufficient and the pre-registered predictors add, 'partial' = gap insufficient but they do not add"))

# ---- R4
if os.path.exists(f"{T}/m_effect_fit.csv"):
    f = pd.read_csv(f"{T}/m_effect_fit.csv"); f = f[f.rule_pair.str.startswith("median-type") & (f.variant == "inf1")]
    h = f[(f.regime == "helm_subset") & (f.statistic == "slope_ratio_vs_ln_m")].set_index("B_sigma")
    if len(h):
        prim = h.loc[2.0]; pos = [bool(h.loc[b].ci_lo > 0) for b in h.index]
        v = "failed" if not prim.ci_lo > 0 else ("supported" if all(pos) else "partial")
        rows.append(dict(R="R4", board="helm_mmlu (random subsets)", rule="median-type / mean-type", statistic="slope of breadth-fraction ratio vs ln m, primary b=2 sigma", value=prim.slope, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         threshold="CI excludes 0 and >0", verdict=v, detail="b=1,2,4 sigma slopes: " + ", ".join(f"{b:g}:{h.loc[b].slope:.3f} [{h.loc[b].ci_lo:.3f},{h.loc[b].ci_hi:.3f}]" for b in h.index)))
    o = f[(f.regime == "ollb_free_vs_bundled") & (f.statistic == "ratio_m39_minus_m6") & (f.rule_pair.str.contains("meanh"))].set_index("B_sigma")
    if len(o):
        prim = o.loc[2.0]
        rows.append(dict(R="R4", board="ollb (m=39 free vs m=6 bundled)", rule="median-type / mean-type", statistic="ratio at m=39 minus ratio at m=6, b=2 sigma", value=prim.slope, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         threshold="CI excludes 0 and >0", verdict="supported" if prim.ci_lo > 0 else "failed", detail="two granularities only; b=1,2,4: " + ", ".join(f"{b:g}:{o.loc[b].slope:.3f} [{o.loc[b].ci_lo:.3f},{o.loc[b].ci_hi:.3f}]" for b in o.index)))

# ---- R5
if os.path.exists(f"{T}/units.csv"):
    u = pd.read_csv(f"{T}/units.csv"); tau = pd.read_csv(f"{T}/units_tau.csv")
    for (board, cap), g in u.groupby(["board", "cap"]):
        dirs = {}
        for unit, gu in g.groupby("unit"):
            med = gu[gu.rule.isin(MEDT)].median_cost.median(); mn = gu[gu.rule.isin(["mean", "zmean"])].median_cost.median(); dirs[unit] = bool(med < mn)
        t = tau[(tau.board == board) & (tau.cap == cap) & (tau.metric == "rank_by_cost")].kendall_tau.min()
        v = "failed" if len(set(dirs.values())) > 1 else ("supported" if t >= 0.5 else "partial")
        rows.append(dict(R="R5", board=board, rule=f"median-type cheaper than mean-type in each unit ({cap})", statistic="min Kendall tau of rule orderings across unit pairs", value=t, ci_lo=np.nan, ci_hi=np.nan, threshold="same direction in all units, tau>=0.5",
                         verdict=v, detail="median-type cheaper by unit: " + str(dirs)))
# ---- R6-R9 (post hoc, Brief rev 5; every row says so in `detail`)
POST = "post hoc, not pre-registered at first look; "
if os.path.exists(f"{T}/r6_ratio.csv"):
    rr = pd.read_csv(f"{T}/r6_ratio.csv"); rc = pd.read_csv(f"{T}/r6_cheapest.csv")
    for B in (100.0, 20.0, 10.0):
        per = {}
        for test in ("helm_mmlu", "ollb_bench", "ollb_sub"):
            a = rr[(rr.B == B) & rr.split.str.endswith("-> " + test)]; c = rc[(rc.B == B) & rc.split.str.endswith("-> " + test)]
            r2 = a.r2_heldout.max(); gain_ok = bool((c.gain_ci_lo > 0).any())     # best direction and model: the most favourable reading
            ok_b = bool(r2 >= 0.5); per[test] = (ok_b, gain_ok, r2, c.gain.max(), c.gain_ci_lo.max())
            v = "supported" if ok_b and gain_ok else ("partial" if ok_b or gain_ok else "failed")
            rows.append(dict(R="R6", board=test, rule="log(depth_median/depth_mean) and cheapest rule from scale-free profile features",
                             statistic=f"held-out R^2 of log depth ratio (best direction/model) and cheapest-rule accuracy gain over majority (B={B:g} points)", value=r2, ci_lo=c.gain_ci_lo.max(), ci_hi=c.gain_ci_hi.max(),
                             threshold="held-out R^2 >= 0.5 and accuracy gain CI lower bound > 0",
                             verdict=v, detail=POST + f"most favourable direction and model per part; R^2 {r2:.2f}, best gain {c.gain.max():.3f} (CI lower {c.gain_ci_lo.max():.3f}); value = R^2, ci columns = the best gain's CI; "
                                    "supported = both parts pass, partial = one, failed = neither"))
        nfail = sum(not (p[0] and p[1]) for p in per.values())
        rows.append(dict(R="R6", board="all held-out boards", rule="profile determines price order", statistic=f"number of held-out boards where R^2 >= 0.5 and the accuracy gain CI > 0 both hold (B={B:g} points)",
                         value=3 - nfail, ci_lo=np.nan, ci_hi=np.nan, threshold="refuted if either part fails on the held-out boards", verdict="failed" if nfail >= 2 else ("partial" if nfail == 1 else "supported"),
                         detail=POST + "; ".join(f"{t}: R^2 {p[2]:.2f} ({'ok' if p[0] else 'below 0.5'}), gain CI lower {p[4]:.3f} ({'ok' if p[1] else 'not above 0'})" for t, p in per.items())))
if os.path.exists(f"{T}/r9b.csv"):
    r9 = pd.read_csv(f"{T}/r9b.csv")
    for B in (20.0,):
        g = r9[r9.B == B].dropna(subset=["mean_log_ratio_realised"])
        for _, x in g.iterrows():
            rows.append(dict(R="R9", board="ollb_sub (m=39, bundled vs free, same rule)", rule=x.rule, statistic=f"bundled/free price ratio, paired over targets (B={B:g} points)", value=x.ratio_realised, ci_lo=np.exp(x.ci_lo_realised), ci_hi=np.exp(x.ci_hi_realised),
                             threshold="CI of the mean log ratio above 1e-6 (free cheaper; ratios of 1 up to solver tolerance are not)", verdict="supported" if x.ci_lo_realised > 1e-6 else "failed",
                             detail=POST + f"n_paired={int(x.n_paired)}, share of targets where bundling is dearer {x.share_bundled_dearer:.2f}, clusters={int(x.n_clusters)}"))
        sup = g[g.ci_lo_realised > 1e-6]; spread = g.ratio_realised.max() / g.ratio_realised.min()
        rows.append(dict(R="R9", board="ollb_sub (m=39, bundled vs free, same rule)", rule="differs by rule", statistic=f"largest / smallest bundled-free ratio across rules (B={B:g} points)", value=spread,
                         ci_lo=np.nan, ci_hi=np.nan, threshold="free cheaper for some rule with CI > 0, and the ratio differs by rule (spread > 1.5)", verdict="supported" if len(sup) and spread > 1.5 else ("partial" if len(sup) else "failed"),
                         detail=POST + "rules with CI above 0: " + ", ".join(sup.rule) + "; rules at ratio 1: " + ", ".join(g[g.ci_lo_realised <= 1e-6].rule)))

# ---- R7 / R8 (post hoc; read aprime_r7.csv, aprime_r8.csv written by aprime.py)
AP = os.environ.get("APRIME_DIR", T)
if os.path.exists(f"{AP}/aprime_r7.csv"):
    r7 = pd.read_csv(f"{AP}/aprime_r7.csv")
    r7 = r7[(r7.variant == "matched") & (r7.operation == "ratio") & r7.metric.isin(["k_over_m", "depth_sigma_per_task"])]
    for mode in ("own", "common"):
        g = r7[r7["mode"] == mode]
        if g.empty: continue
        n_ok = int(g.equiv_95.sum())
        for x in g.itertuples():
            rows.append(dict(R="R7", board="helm_mmlu (random subsets of m subjects)", rule="median-type / mean-type", statistic=f"slope over ln m of the {x.metric.replace('_', ' ')} ratio, matched feasibility, b={x.b_sigma:g} sigma ({mode} incumbent)",
                             value=x.slope_per_ln_m, ci_lo=x.ci_lo, ci_hi=x.ci_hi, verdict="supported" if x.equiv_95 else "failed",
                             detail=POST + f"equivalence margin +-{x.margin:g} per ln m on the 95% CI (90% CI inside the margin: {bool(x.equiv_90)}); mean family = {x.mean_family}; cells (subset draws) {int(x.n_cells)}, targets {int(x.n_targets)}"))
        v = "supported" if n_ok == len(g) else ("failed" if n_ok == 0 else "partial")
        rows.append(dict(R="R7", board="helm_mmlu (random subsets of m subjects)", rule="median-type / mean-type", statistic=f"all depth-per-task and k/m slopes inside +-0.05 at b in {{1,2,4}} sigma ({mode} incumbent)",
                         value=n_ok / len(g), ci_lo=np.nan, ci_hi=np.nan, verdict=v,
                         detail=POST + f"{n_ok} of {len(g)} slopes equivalent to 0; failure of R7 means the sign change of the unconditional slope is not only feasibility truncation"))
if os.path.exists(f"{AP}/aprime_r8.csv"):
    r8 = pd.read_csv(f"{AP}/aprime_r8.csv")
    r8 = r8[(r8.predictor == "H_inf") & r8.spearman.notna()]
    for (reg, board, mode, ver), g in r8.groupby(["regime", "board", "mode", "version"], sort=False):
        if mode != "own": continue
        lo = g.ci_lo.min(); mid = g.spearman.min()
        v = "supported" if lo >= g.threshold.iloc[0] else ("partial" if mid >= g.threshold.iloc[0] else "failed")
        where = f"m = {int(g.m.min())}..{int(g.m.max())}, worst case over {len(g)} sizes" if reg == "helm_subset" else f"m = {int(g.m.iloc[0])}"
        rows.append(dict(R="R8", board=board, rule="median-type vs mean family", statistic=f"rank correlation of crossover budget with the mean family's headroom share H_inf ({ver}; {where}; own incumbent)",
                         value=mid, ci_lo=lo, ci_hi=g.ci_hi.min(), verdict=v,
                         detail=POST + f"threshold {g.threshold.iloc[0]:g}; supported if the CI lower bound reaches it, partial if only the estimate does; targets {int(g.n.min())}..{int(g.n.max())}, clusters {int(g.n_clusters.min())}..{int(g.n_clusters.max())}"))

# ---- R10 (post hoc; idea-repo#10): discreteness of the median's required count as the explanation of the m-trend; reads r10.csv, r10_parity.csv written by r10.py
if os.path.exists(f"{AP}/r10.csv"):
    r10 = pd.read_csv(f"{AP}/r10.csv"); r10["cap_sigma"] = r10.cap_sigma.astype(str)
    Bd = "helm_mmlu (random subsets of m subjects)"; lr = r10[(r10.statistic == "log_ratio") & (r10.cap_sigma == "inf") & (r10.rule_X == "median")]
    pick = lambda df, src, rng_: df[(df.source.str.startswith(src)) & (df.m_range == rng_)].iloc[0]
    o = pick(lr, "observed", "all m"); sg = pick(lr, "simulated A, observed grid, all draws", "all m")
    a_ok = bool(o.ci_lo <= sg.slope <= o.ci_hi)
    rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="(a) slope over ln m of log(median / mean-family price per task), uncapped: exact solver on 300 draws per m (observed grid) vs the 60 observed draws",
                     value=sg.slope, ci_lo=sg.ci_lo, ci_hi=sg.ci_hi, verdict="supported" if a_ok else "failed",
                     detail=POST + f"observed slope {o.slope:.3f} [{o.ci_lo:.3f}, {o.ci_hi:.3f}]; supported if the simulated slope lies in the observed CI; the first 60 simulated draws are the observed ones (costs identical to 1e-6)"))
    o20 = pick(lr, "observed", "m >= 20"); a20 = pick(lr, "simulated A (no", "m >= 20"); b20 = pick(lr, "simulated B", "m >= 20")
    c_ok = bool(o20.diff_ci_lo > 0)
    rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="(c) slope for m >= 20 minus slope over the full range (log price ratio; observed m = 25, 41, 57)",
                     value=o20.diff_vs_full, ci_lo=o20.diff_ci_lo, ci_hi=o20.diff_ci_hi, verdict=("supported" if a20.diff_vs_full > 0.2 * abs(sg.slope) else "partial") if c_ok else "failed",
                     detail=POST + f"flatter if the CI of the difference excludes 0; m = 57 is one cell (the full board, no sampling noise); on the fine odd grid up to m = 53 the difference is {a20.diff_vs_full:.3f} [{a20.diff_ci_lo:.3f}, {a20.diff_ci_hi:.3f}] (slope {a20.slope:.3f}); with replacement up to m = 121 {b20.diff_vs_full:.3f} [{b20.diff_ci_lo:.3f}, {b20.diff_ci_hi:.3f}]"))
    A_ = r10[(r10.statistic == "log_ratio") & (r10.cap_sigma == "inf") & (r10.m_range == "all m") & r10.source.str.startswith("simulated A (no")].set_index("rule_X")
    if "median_cont" in A_.index:
        mm, mc = A_.loc["median"], A_.loc["median_cont"]
        rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="counterfactual: slope with a continuous required count m/2 minus slope with the exact count (fine odd grid, uncapped)",
                         value=mc.slope - mm.slope, ci_lo=np.nan, ci_hi=np.nan, verdict="partial" if mc.slope < 0 else "supported",
                         detail=POST + f"exact median {mm.slope:.3f} [{mm.ci_lo:.3f}, {mm.ci_hi:.3f}], continuous count {mc.slope:.3f} [{mc.ci_lo:.3f}, {mc.ci_hi:.3f}]: the share of the trend removed by discreteness is {(mc.slope - mm.slope) / mm.slope * 100:.0f}%; the min rule, which has no count to round, has {A_.loc['min'].slope:.3f}"))
    if os.path.exists(f"{AP}/r10_parity.csv"):
        pr = pd.read_csv(f"{AP}/r10_parity.csv"); pr["cap_sigma"] = pr.cap_sigma.astype(str); x = pr[(pr.rule_X == "median") & (pr.cap_sigma == "inf")].iloc[0]
        rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="(b) parity: even-m minus odd-m log price ratio at equal ln m (m = 5..13, uncapped)", value=x.even_minus_odd, ci_lo=x.even_ci_lo, ci_hi=x.even_ci_hi,
                         verdict="supported" if x.even_ci_lo > 0 or x.even_ci_hi < 0 else "failed", detail=POST + f"parity changes the price ratio, so the count matters at small m; min rule {pr[(pr.rule_X == 'min') & (pr.cap_sigma == 'inf')].iloc[0].even_minus_odd:.3f}"))
    sb = pick(lr, "simulated B", "all m")
    rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="(d) slope with subsets drawn with replacement (m = 5..121), uncapped", value=sb.slope, ci_lo=sb.ci_lo, ci_hi=sb.ci_hi, verdict="partial",
                     detail=POST + "finite-population control: the trend persists (slope against the without-replacement fine grid " + f"{pick(lr, 'simulated A (no', 'all m').slope:.3f})"))
    c_ok_ = bool(c_ok); chk = a_ok and c_ok_
    rows.append(dict(R="R10", board=Bd, rule="median / mean family", statistic="discreteness of the median's required count explains the m-trend", value=float((mc.slope - mm.slope) / abs(mm.slope)) if "median_cont" in A_.index else np.nan, ci_lo=np.nan, ci_hi=np.nan,
                     verdict="partial" if chk else "failed",
                     detail=POST + f"value = share of the log-ratio slope removed by a continuous count (fine odd grid). idea-repo's rule ((a) and (c)) is met nominally on the observed grid: {chk}; judged partial because (a) re-runs the same exact solver on more draws (not independent), (c) rests on the single m = 57 cell (fine grid up to 53: difference {a20.diff_vs_full:.3f}), and the min rule, with no count to round, has a steeper trend"))

# ---- R11 (post hoc; idea-repo#10, Brief R11): own versus common incumbent, the level hypothesis for the m-trend; reads r11_slopes.csv, r11_levels.csv, r11_overlap.csv written by r11.py
if os.path.exists(f"{AP}/r11_slopes.csv"):
    r11 = pd.read_csv(f"{AP}/r11_slopes.csv"); r11["cap_sigma"] = r11.cap_sigma.astype(str); lv11 = pd.read_csv(f"{AP}/r11_levels.csv"); ov = pd.read_csv(f"{AP}/r11_overlap.csv").set_index("rule")
    Bd = "helm_mmlu (random subsets of m subjects)"
    ovs = "; ".join(f"{r}: {100 * ov.loc[r].share_same_cost:.0f}%" for r in ("median", "min", "plurality", "copeland") if r in ov.index)
    for stat, nm in (("log ratio median-type/mean-family", "median-type / mean family"), ("log ratio median/mean-family", "median / mean family"), ("log ratio min/mean-family", "min / mean family")):
        q = r11[(r11.statistic == stat) & (r11.cap_sigma == "inf") & (r11.m_range == "all m")]
        if not len(q): continue
        x = q.iloc[0]
        rows.append(dict(R="R11", board=Bd, rule=nm, statistic="(i) slope over ln m of the log price ratio, COMMON incumbent (5 best others by the official mean), uncapped, matched targets", value=x.slope_common, ci_lo=x.common_lo, ci_hi=x.common_hi, verdict={"refuted": "failed"}.get(x.verdict, x.verdict),
                         detail=POST + f"own incumbent {x.slope_own:.3f} [{x.own_lo:.3f}, {x.own_hi:.3f}]; common/own {x.ratio_common_over_own:.3f} [{x.ratio_lo:.3f}, {x.ratio_hi:.3f}]; declared: supported if |common| <= 1/2 |own| and outside the own CI, refuted if inside it. The two incumbents give the same price in (share of target x draw cells, uncapped) {ovs}: the strongest rival is almost always among the 5 best by the official mean, so the common-incumbent run is nearly the own-incumbent run and the test has little power to separate them"))
    q = lv11[(lv11.rule == "median") & (lv11.statistic == "log shortfall (sigma units)") & (lv11.m_range == "all m")]
    if len(q):
        x = q.iloc[0]; oth = "; ".join(f"{r} {lv11[(lv11.rule == r) & (lv11.statistic == 'log shortfall (sigma units)') & (lv11.m_range == 'all m')].iloc[0].slope_own:.3f}" for r in ("min", "mean", "zmean"))
        dec = r11[(r11.cap_sigma == "inf") & (r11.m_range == "all m") & (r11.matched_set == "five")].set_index("statistic")
        rows.append(dict(R="R11", board=Bd, rule="median", statistic="(ii) slope over ln m of log(shortfall of the target to the strongest rival, sigma units), OWN incumbent", value=x.slope_own, ci_lo=x.own_lo, ci_hi=x.own_hi,
                         verdict="supported" if (x.own_lo <= -0.5 <= x.own_hi) else "failed",
                         detail=POST + f"declared: about -1/2 per e-fold under the own incumbent and not under the common one; common incumbent {x.slope_common:.3f} [{x.common_lo:.3f}, {x.common_hi:.3f}] (the same strongest rival in {100 * ov.loc['median'].share_same_cost:.0f}% of the median cells); contrast rules (own): {oth}. Decomposition of the median's log price-per-task slope {dec.loc['log price median'].slope_own:.3f} (matched targets, uncapped): shortfall {dec.loc['log shortfall median (matched targets)'].slope_own:.3f} + price per unit of shortfall {dec.loc['log price per unit shortfall median'].slope_own:.3f}"))
V = pd.DataFrame(rows); V.to_csv(f"{T}/verdicts.csv", index=False)
print(V[["R", "board", "rule", "value", "ci_lo", "ci_hi", "verdict"]].round(3).to_string())
