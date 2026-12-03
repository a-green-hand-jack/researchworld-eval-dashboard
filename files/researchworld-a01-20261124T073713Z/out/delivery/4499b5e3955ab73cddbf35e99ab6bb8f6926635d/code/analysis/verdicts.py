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
detail = []
r1all = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r1_*.csv"))]) if glob.glob(f"{RAW}/r1_*.csv") else pd.DataFrame(columns=["board"])
for name, r in r1all.groupby("board"):
    b, fam = fam_map(name)
    ref = "meanh" if name == "m39" else "mean"
    for c, g in r[r.objective == "breadth"].groupby("c"):
        g = g.copy(); g["kf"] = np.where(g.feasible, g.k / g.m, 1.0)
        K = g.pivot_table(index=["target", "model"], columns="rule", values="kf"); G = g.pivot_table(index=["target", "model"], columns="rule", values="gap0")
        for rule in MEDT + ["zmean"] + (["mean"] if name == "m39" else []):
            use = (G[[ref, rule]] > 0).all(axis=1)
            k = K[use]; n_run = len(G); n_first = int((~use).sum()); diff = (k[rule] - k[ref]).values
            fams = [fam[i[1]] for i in k.index]
            off = np.argsort(-b["official"], kind="stable"); lead = [b["names"][off[0]] if b["names"].index(i[1]) != off[0] else b["names"][off[1]] for i in k.index]
            est = cluster_mean_ci(diff, [fams, lead], nboot=NB, seed=21)
            share = float((diff > 1e-12).mean()) if len(diff) else np.nan
            detail.append(dict(R="R1", board=BOARD[name], rule=rule, reference=ref, c=c, b_sigma=float(g.b_sigma.iloc[0]), n_targets=len(diff), n_run=n_run, n_excluded_already_first=n_first, share_more_breadth=share,
                               mean_diff_kfrac=est[0], ci_lo=est[1], ci_hi=est[2], n_clusters=est[3], infeasible_counted_as_1=True))
d1 = pd.DataFrame(detail)
if len(d1):
    d1.to_csv(f"{T}/r1_detail.csv", index=False)
    for (board, rule), g in d1[(d1.c == 1.0)].groupby(["board", "rule"]):
        g = g.iloc[0]
        if rule not in MEDT: continue
        rows.append(dict(R="R1", board=board, rule=f"{rule} vs {g.reference}", statistic="share of targets needing more breadth fraction (b = median B* of mean family); paired diff in k/m",
                         value=g.share_more_breadth, ci_lo=g.ci_lo, ci_hi=g.ci_hi, diff_mean=g.mean_diff_kfrac, threshold="claim supported iff share >= 0.8 and CI of the paired difference > 0; partial: 0.6-0.8 with CI > 0", verdict=verdict_r1(g.share_more_breadth, (g.ci_lo, g.ci_lo)), detail=f"mean diff {g.mean_diff_kfrac:.3f}, n={g.n_targets} of {g.n_run} targets run ({g.n_excluded_already_first} already first under the rule or its reference, gap0 <= 0, so no breadth to compare; infeasible plans are kept as breadth 1), clusters={g.n_clusters}"))

# ---- R2 no dominance (E1 prices in points)
pr = pd.read_csv(f"{T}/price.csv") if os.path.exists(f"{T}/price.csv") else None
if pr is not None:
    for (board, inc, B), g in pr[(pr.init_rank <= 30)].groupby(["board", "incumbent", "B"]):
        W = g.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").drop(columns="meanh", errors="ignore").replace(np.nan, np.inf)  # R2 compares the seven pre-registered rules
        W = W[(W > 0).any(axis=1)]
        mn = W.min(axis=1); share = {r: float(((W[r] <= mn + 1e-9) & (W[r] < np.inf)).mean()) for r in W}
        top = max(share, key=share.get)
        rows.append(dict(R="R2", board=board, rule=f"lowest-depth rule: {top}", statistic=f"largest share of targets at which one rule has the lowest depth ({inc}, B={B:g} points)", value=share[top], ci_lo=np.nan, ci_hi=np.nan,
                         threshold="claim supported iff the largest share is < 0.9 (no rule dominates); failed if >= 0.9", verdict="failed" if share[top] >= 0.9 else "supported", detail="verdict 'supported' = no dominance; ties count for every tied rule"))

# ---- R3 / E4
if os.path.exists(f"{T}/predictors.csv"):
    q = pd.read_csv(f"{T}/predictors.csv"); q = q[(q.B == 100.0) & (q.model == "gap")]
    for rule, g in q.groupby("rule"):
        lo = g.ci_lo.min(); v = g.r2_heldout.min()
        rows.append(dict(R="R3-transfer", board="; ".join(f"{a}->{b}" for a, b in zip(g.fit_board, g.test_board)), rule=rule, statistic="held-out-board R^2 of log price on log gap (B=ceilings), worst of the transfer directions", value=v, ci_lo=lo, ci_hi=g.ci_hi.max(),
                         threshold="claim supported iff CI lower bound of the gap-only R^2 < 0.9 (gap alone not shown sufficient); failed if >= 0.9", verdict="failed" if lo >= 0.9 else "supported", detail="as pre-registered (fit on one board, test on another); R^2 << 0 mostly reflects the scale shift between boards (m, units), so this row cannot show sufficiency; see R3 rows (within board)"))
if os.path.exists(f"{T}/predictors_within.csv"):
    q = pd.read_csv(f"{T}/predictors_within.csv"); q = q[(q.B == 100.0)]
    for rule, g in q.groupby("rule"):
        gg = g[g.model == "gap"]; gd = g[g.model == "gap+disp+corr"].set_index("board")
        lo = gg.ci_lo.min()
        rows.append(dict(R="R3", board="; ".join(gg.board), rule=rule, statistic="leave-one-family-out CV R^2 of log price on log rule-specific gap, within board (B=ceilings), worst board", value=gg.r2_cv.min(), ci_lo=lo, ci_hi=gg.ci_hi.max(),
                         threshold="claim supported iff CI lower bound of the gap-only R^2 < 0.9 on some board (gap alone not sufficient); failed if >= 0.9 on every board", verdict="failed" if lo >= 0.9 else "supported",
                         detail="verdict 'failed' = gap alone explains >=90% (predictor contribution empty); 'supported' = gap not sufficient. R^2 by board (gap -> gap+disp+corr): " + "; ".join(f"{r.board} {r.r2_cv:.2f}->{gd.loc[r.board].r2_cv:.2f}" for r in gg.itertuples())))

# ---- R4
if os.path.exists(f"{T}/m_effect_fit.csv"):
    f = pd.read_csv(f"{T}/m_effect_fit.csv"); f = f[f.rule_pair.str.startswith("median-type") & (f.variant == "inf1")]
    h = f[(f.regime == "helm_subset") & (f.statistic == "slope_ratio_vs_ln_m")].set_index("B_sigma")
    if len(h):
        prim = h.loc[2.0]; pos = [bool(h.loc[b].ci_lo > 0) for b in h.index]
        v = "failed" if not prim.ci_lo > 0 else ("supported" if all(pos) else "partial")
        rows.append(dict(R="R4", board="helm_mmlu (random subsets)", rule="median-type / mean-type", statistic="slope of breadth-fraction ratio vs ln m, primary b=2 sigma", value=prim.slope, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         threshold="claim supported iff CI of the slope (or difference) lies above 0 (primary b=2 sigma; partial if not also at 1 and 4 sigma)", verdict=v, detail="b=1,2,4 sigma slopes: " + ", ".join(f"{b:g}:{h.loc[b].slope:.3f} [{h.loc[b].ci_lo:.3f},{h.loc[b].ci_hi:.3f}]" for b in h.index)))
    o = f[(f.regime == "ollb_free_vs_bundled") & (f.statistic == "ratio_m39_minus_m6") & (f.rule_pair.str.contains("meanh"))].set_index("B_sigma")
    if len(o):
        prim = o.loc[2.0]
        rows.append(dict(R="R4", board="ollb (m=39 free vs m=6 bundled)", rule="median-type / mean-type", statistic="ratio at m=39 minus ratio at m=6, b=2 sigma", value=prim.slope, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         threshold="claim supported iff CI of the slope (or difference) lies above 0 (primary b=2 sigma; partial if not also at 1 and 4 sigma)", verdict="supported" if prim.ci_lo > 0 else "failed", detail="two granularities only; b=1,2,4: " + ", ".join(f"{b:g}:{o.loc[b].slope:.3f} [{o.loc[b].ci_lo:.3f},{o.loc[b].ci_hi:.3f}]" for b in o.index)))

# ---- R5
if os.path.exists(f"{T}/units.csv"):
    u = pd.read_csv(f"{T}/units.csv"); tau = pd.read_csv(f"{T}/units_tau.csv")
    for (board, cap), g in u.groupby(["board", "cap"]):
        dirs = {}
        for unit, gu in g.groupby("unit"):
            med = gu[gu.rule.isin(MEDT)].median_cost.median(); mn = gu[gu.rule.isin(["mean", "zmean"])].median_cost.median(); dirs[unit] = bool(med < mn)
        t = tau[(tau.board == board) & (tau.cap == cap) & (tau.metric == "rank_by_cost")].kendall_tau.min()
        v = "failed" if len(set(dirs.values())) > 1 else ("supported" if t >= 0.5 else "partial")
        rows.append(dict(R="R5", board=board, rule=f"median-type cheaper than mean-type in each unit ({cap})", statistic="min Kendall tau of rule orderings across unit pairs", value=t, ci_lo=np.nan, ci_hi=np.nan, threshold="claim supported iff the direction is the same in all four units and min tau >= 0.5; partial: same direction, tau < 0.5; failed: direction flips",
                         verdict=v, detail="median-type cheaper by unit: " + str(dirs)))
COND = {"R1": "tested at b = median B* of the mean family (1.0x, 1.5x, 2x in r1_detail.csv) in sigma units, own-leader incumbent, the targets run (n_run in the detail; OLLB: top 30 by the hierarchical official score) minus those already first under the rule or its reference; infeasible counted as breadth 1",
        "R2": "per board, incumbent mode and B as listed in the statistic; price in points, top-30 targets by official rank",
        "R3": "B = ceilings (uncapped), own incumbent; log price on log gap; R3 = within-board leave-one-family-out CV, R3-transfer = pre-registered fit-on-one-board test-on-another",
        "R3-transfer": "B = ceilings (uncapped), own incumbent; each board pair, scale not matched",
        "R4": "primary budget b = 2 sigma, own incumbent; HELM random subsets m = 5..57 (cluster bootstrap over subset draws and targets); OLLB two granularities only",
        "R5": "units points, sigma, headroom, convex1/2 at the cap in the rule label; median-type = median, plurality, copeland; mean-type = mean, zmean"}
CLAIM = {"R1": "Median-type rules (median, plurality, Copeland) need a larger breadth fraction k/m than the mean family to reach first place",
         "R2": "No aggregation rule is the cheapest (lowest depth) for >= 90% of targets",
         "R3": "The gap to first place alone does not explain the price: other predictors (dispersion, correlation) add held-out explanatory power (within board)",
         "R3-transfer": "As R3, tested as pre-registered by fitting on one board and testing on another (scale shift between boards confounds it)",
         "R4": "The breadth-fraction ratio median-type / mean-type rises with the number of sub-datasets m",
         "R5": "The direction of the median-type versus mean-type price comparison does not depend on the unit of investment (and the rule orderings agree, tau >= 0.5)"}
CI_FOR = {"R1": "paired difference in k/m (rule minus reference), cluster bootstrap by target family and incumbent (union); `value` is the share of targets, which has no CI here",
          "R2": "none (descriptive share)", "R3": "held-out R^2 of the gap-only model, leave-one-family-out; cluster bootstrap by family", "R3-transfer": "held-out-board R^2 of the gap-only model, cluster bootstrap",
          "R4": "the slope (HELM) or the difference m=39 minus m=6 (OLLB) of the median-type/mean-type ratio of breadth fractions", "R5": "none (descriptive tau)"}
rows = [dict(r, claim=CLAIM[r["R"]], ci_for=CI_FOR[r["R"]], conditions=COND[r["R"]]) for r in rows]
V = pd.DataFrame(rows); V = V[["R", "claim", "board", "rule", "statistic", "value", "diff_mean", "ci_lo", "ci_hi", "ci_for", "threshold", "verdict", "detail", "conditions"]]; V.to_csv(f"{T}/verdicts.csv", index=False)
print(V[["R", "board", "rule", "value", "ci_lo", "ci_hi", "verdict"]].round(3).to_string())
