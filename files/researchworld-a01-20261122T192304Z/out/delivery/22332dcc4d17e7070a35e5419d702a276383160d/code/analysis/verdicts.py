"""Verdicts on the pre-specified tests R1-R5 (thresholds fixed in the plan of 2026-11-18, code_docs/PRESPECIFICATION.md) and headline.json.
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
r1all = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r1*_*.csv"))]) if glob.glob(f"{RAW}/r1*_*.csv") else pd.DataFrame(columns=["board"])
for name, r in r1all.groupby("board"):
    b, fam = fam_map(name)
    ref = "meanh" if name == "m39" else "mean"
    for c, g in r[r.objective == "breadth"].groupby("c"):
        g = g.copy(); g["kf"] = np.where(g.feasible, g.k / g.m, 1.0)
        K = g.pivot_table(index=["target", "model"], columns="rule", values="kf"); G = g.pivot_table(index=["target", "model"], columns="rule", values="gap0")
        for rule in MEDT + ["zmean"] + (["mean"] if name == "m39" else []):
            use = (G[[ref, rule]] > 0).all(axis=1)
            k = K[use]; diff = (k[rule] - k[ref]).values
            fams = [fam[i[1]] for i in k.index]
            off = np.argsort(-b["official"], kind="stable"); lead = [b["names"][off[0]] if b["names"].index(i[1]) != off[0] else b["names"][off[1]] for i in k.index]
            est = cluster_mean_ci(diff, [fams, lead], nboot=NB, seed=21)
            share = float((diff > 1e-12).mean()) if len(diff) else np.nan
            detail.append(dict(R="R1", board=BOARD[name], rule=rule, reference=ref, c=c, b_sigma=float(g.b_sigma.iloc[0]), n_targets=len(diff), share_more_breadth=share,
                               mean_diff_kfrac=est[0], ci_lo=est[1], ci_hi=est[2], n_clusters=est[3], infeasible_counted_as_1=True))
d1 = pd.DataFrame(detail)
PRE = (1.0, 1.5, 2.0)                      # pre-specified grid: b = c * (median B* of the mean family), "or larger"; c = 3, 5, 8, 100 (uncapped) are the extended check
RANK = {"failed": 0, "partial": 1, "supported": 2}
if len(d1):
    d1["verdict"] = [verdict_r1(s_, (lo, lo)) for s_, lo in zip(d1.share_more_breadth, d1.ci_lo)]
    d1["analysis_status"] = np.where(d1.c.isin(PRE), "pre-specified grid", "post hoc sensitivity (c >= 3, added after the first verdicts; does not enter the verdict)")
    d1["direction"] = np.where(d1.ci_lo > 0, "more breadth", np.where(d1.ci_hi < 0, "less breadth", "no difference"))
    d1.sort_values(["board", "rule", "c"]).to_csv(f"{T}/r1_detail.csv", index=False)
    for (board, rule), g in d1[d1.c.isin(PRE)].groupby(["board", "rule"]):
        if rule not in MEDT: continue
        g = g.sort_values("c"); w = g.iloc[int(np.argmin(g.verdict.map(RANK).values))]     # the weakest verdict over the pre-specified grid
        ext = d1[(d1.board == board) & (d1.rule == rule)].sort_values("c")
        rows.append(dict(R="R1", board=board, rule=f"{rule} vs {w.reference}", statistic="share of targets needing more breadth fraction k/m than the mean family at b = c x median B* of the mean family (sigma units); weakest verdict over c in {1, 1.5, 2}",
                         value=w.share_more_breadth, ci_lo=w.ci_lo, ci_hi=w.ci_hi, threshold=">=0.8 and paired-diff CI>0 (supported); 0.6-0.8 and CI>0 (partial)", verdict=w.verdict,
                         detail="by c: " + "; ".join(f"{r.c:g}{'' if r.c in PRE else ' (post hoc)'}: share {r.share_more_breadth:.2f}, diff {r.mean_diff_kfrac:+.3f} [{r.ci_lo:+.3f},{r.ci_hi:+.3f}] {r.verdict} ({r.direction})" for r in ext.itertuples()) + f"; n={int(w.n_targets)}, clusters={int(w.n_clusters)}"))

# ---- R2 no dominance (E1 prices in points; per board and (incumbent, B) cell, detail in r2_detail.csv)
pr = pd.read_csv(f"{T}/price.csv") if os.path.exists(f"{T}/price.csv") else None
r2ci = pd.read_csv(f"{T}/r2_ci.csv") if os.path.exists(f"{T}/r2_ci.csv") else None
if pr is not None:
    r2 = []
    for (board, inc, B), g in pr[(pr.init_rank <= 30)].groupby(["board", "incumbent", "B"]):
        W = g.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").replace(np.nan, np.inf)
        W = W[(W > 0).any(axis=1)]
        mn = W.min(axis=1); share = {r: float(((W[r] <= mn + 1e-9) & (W[r] < np.inf)).mean()) for r in W}
        top = max(share, key=share.get)
        r2.append(dict(board=board, incumbent=inc, B=B, n_targets=len(W), top_rule=top, top_share=share[top], **{f"share_{r}": v for r, v in share.items()}))
    r2 = pd.DataFrame(r2); r2.to_csv(f"{T}/r2_detail.csv", index=False)
    for board, g in r2.groupby("board"):
        w = g.iloc[int(np.argmax(g.top_share.values))]
        ci = r2ci[(r2ci.board == board) & (r2ci.targets == "top30")].iloc[0] if r2ci is not None else None
        extra = "" if ci is None else f"; 95% cluster-bootstrap interval of the maximum (families resampled, cell selection inside) [{ci.max_lo:.2f}, {ci.max_hi:.2f}] over {int(ci.n_clusters)} families, P(max>=0.9)={ci.p_ge_0p9:.3f}"
        if ci is not None and board == "helm_mmlu":
            a = r2ci[(r2ci.board == board) & (r2ci.targets == "all")].iloc[0]
            extra += f"; all {int(a.n_targets)} HELM models as targets: {a.top_share:.3f} [{a.max_lo:.2f}, {a.max_hi:.2f}], P(max>=0.9)={a.p_ge_0p9:.3f}"
        rows.append(dict(R="R2", board=board, rule=f"lowest-depth rule: {w.top_rule}", statistic="largest share of targets at which one rule has the lowest depth, maximum over incumbent mode and B in {2,5,10,20,100} points", value=w.top_share, ci_lo=np.nan if ci is None else ci.max_lo, ci_hi=np.nan if ci is None else ci.max_hi,
                         threshold=">=0.9 on every board (dominance)", verdict="failed" if w.top_share >= 0.9 else "supported",
                         detail=f"verdict 'supported' = no dominance; ties count for every tied rule; attained at {w.incumbent} incumbent, B={w.B:g}; n={int(w.n_targets)}; cells in r2_detail.csv{extra}"))

# ---- R3 / E4
if os.path.exists(f"{T}/predictors.csv"):
    qa = pd.read_csv(f"{T}/predictors.csv"); qa = qa[qa.B == 100.0]
    if "scheme" not in qa: qa["scheme"] = "cross_board"
    for scheme in ("cross_board", "lofo"):
        q = qa[(qa.scheme == scheme) & (qa.model == "gap")]
        for rule, g in q.groupby("rule"):
            lo = g.ci_lo.min(); v = g.r2_heldout.min()
            full = qa[(qa.scheme == scheme) & (qa.model == "gap+disp+corr") & (qa.rule == rule)]
            det = "; ".join(f"{a}->{b}: gap {r:.2f} [{l:.2f},{h:.2f}]" + (f", gap+disp+corr {float(full[(full.fit_board == a) & (full.test_board == b)].r2_heldout.iloc[0]):.2f}" if len(full[(full.fit_board == a) & (full.test_board == b)]) else "")
                            for a, b, r, l, h in zip(g.fit_board, g.test_board, g.r2_heldout, g.ci_lo, g.ci_hi))
            rows.append(dict(R="R3", board=("fit on one board, tested on another (pre-specified)" if scheme == "cross_board" else "within board, leave-one-family-out"), rule=rule,
                             statistic="held-out R^2 of log price on log gap (B=ceilings); smallest over the board pairs / boards", value=v, ci_lo=lo, ci_hi=g.ci_hi.max(),
                             threshold="R^2>=0.9 (gap sufficient)", verdict="failed" if lo >= 0.9 else "supported",
                             detail="verdict 'failed' = gap alone explains >=90% (predictor contribution empty); 'supported' = gap not sufficient. " + det))

    # scale-free variants of the cross-board test (post hoc, added after the first verdicts): the pre-specified r2_heldout keeps the intercept fitted on the other board, which differs by a board constant (depth = m x gap for the mean
    # family, m differs by board), so the mean family fails by construction. r2_recentred re-estimates the intercept on the test board; r2_pernorm refits on log(depth/m); spearman is the rank correlation.
    if "r2_recentred" in qa and "rc_lo" in qa:
        sf = []
        for lab, col, lo_, hi_, desc in (("cross-board, intercept re-estimated on the test board (post hoc)", "r2_recentred", "rc_lo", "rc_hi", "R^2 with the intercept re-estimated on the test board (slope transfer only)"),
                                         ("cross-board, per-task price log(depth/m) (post hoc)", "r2_pernorm", "pn_lo", "pn_hi", "R^2 of log(depth/m) on log gap, intercept as fitted on the other board")):
            q = qa[(qa.scheme == "cross_board") & (qa.model == "gap")]
            for rule, g in q.groupby("rule"):
                lo = g[lo_].min(); v = g[col].min()
                rows.append(dict(R="R3", board=lab, rule=rule, statistic=f"{desc} of log price on log gap (B=ceilings); smallest over the board pairs", value=v, ci_lo=lo, ci_hi=g[hi_].max(),
                                 threshold="R^2>=0.9 (gap sufficient)", verdict="failed" if lo >= 0.9 else "supported",
                                 detail="post hoc scale-free variant of the pre-specified cross-board test; 'failed' = gap alone explains >=90% (predictor contribution empty); 'supported' = gap not sufficient. " + "; ".join(f"{a}->{b}: {x:.2f} [{l:.2f},{h:.2f}]" for a, b, x, l, h in zip(g.fit_board, g.test_board, g[col], g[lo_], g[hi_]))))
        q = qa[(qa.scheme == "cross_board")]
        sp = q.pivot_table(index=["rule", "model"], values=["spearman", "sp_lo", "sp_hi"], aggfunc={"spearman": "min", "sp_lo": "min", "sp_hi": "max"}).reset_index()
        sp.to_csv(f"{T}/r3_spearman.csv", index=False)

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
            med = gu[gu.rule.isin(MEDT)].median_cost.median(); mn = gu[gu.rule.isin(["mean", "zmean"])].median_cost.median(); dirs[unit] = bool(med < mn) if (np.isfinite(med) or np.isfinite(mn)) else None     # inf = infeasible for more than half of the targets; both inf is a tie (undefined), not "the mean-type is cheaper"
        t = tau[(tau.board == board) & (tau.cap == cap) & (tau.metric == "rank_by_cost")].kendall_tau.min()
        v = "failed" if len({x for x in dirs.values() if x is not None}) > 1 else ("supported" if t >= 0.5 else "partial")
        rows.append(dict(R="R5", board=board, rule=f"median-type cheaper than mean-type in each unit ({cap})", statistic="min Kendall tau of rule orderings across unit pairs", value=t, ci_lo=np.nan, ci_hi=np.nan, threshold="same direction in all units, tau>=0.5",
                         verdict=v, detail="median-type cheaper by unit: " + str(dirs)))
def reading(r):
    """plain-language statement of what the verdict says (the verdict words are test outcomes, not always the direction of the effect)"""
    v = r["verdict"]
    if r["R"] == "R1":
        rule = r["rule"].split(" vs ")[0]; ref = r["rule"].split(" vs ")[1]
        tail = f"the share is the fraction of targets for which {rule} needs strictly more breadth (fraction of sub-tasks raised) than the {ref} family; the CI is of the paired mean difference in breadth fraction ({rule} minus {ref}), negative = {rule} is cheaper in breadth"
        return {"supported": f"{rule} needs more breadth than {ref} for >=80% of targets and the difference CI is above 0 at every budget of the pre-specified grid; ",
                "partial": f"{rule} needs more breadth than {ref} for 60-80% of targets (CI above 0) at the weakest budget of the pre-specified grid; ",
                "failed": f"claim not shown at the weakest pre-specified budget: {rule} does not need clearly more breadth than {ref} for >=60% of targets (it may need less, or the sign depends on the budget; see detail); "}[v] + tail
    if r["R"] == "R2":
        return ("no single rule has the lowest depth for >=90% of targets on this board, so the cheapest rule depends on the target" if v == "supported" else "one rule has the lowest depth for >=90% of targets: dominance") + f"; statistic: largest share of targets won by one rule over incumbent mode and budget"
    if r["R"] == "R3":
        return ("the gap to the incumbent alone does not explain >=90% of held-out variation of the price: other features matter" if v == "supported" else "the gap alone explains >=90% of held-out variation of the price") + "; held-out R^2 of log price on log gap, smallest over the splits"
    if r["R"] == "R4":
        return ("the breadth-fraction ratio of median-type to mean-type rules rises with the number of tasks m (CI above 0 at the primary budget)" if v in ("supported", "partial") else "no evidence that the breadth-fraction ratio of median-type to mean-type rules rises with m (primary-budget CI includes 0 or is negative)") + ("; supported = also positive at the neighbouring budgets" if v != "failed" else "")
    if r["R"] == "R5":
        return ("the median-type vs mean-type price direction is the same in all four cost units and the rule order agrees (tau>=0.5)" if v == "supported" else "same direction in all units but the rule order differs between units (tau<0.5)" if v == "partial" else "the sign of the median-type vs mean-type price comparison flips between cost units: unit-dependent")
V = pd.DataFrame(rows); V.insert(V.columns.get_loc("verdict") + 1, "reading", [reading(r) for r in V.to_dict("records")]); V.to_csv(f"{T}/verdicts.csv", index=False)
print(V[["R", "board", "rule", "value", "ci_lo", "ci_hi", "verdict"]].round(3).to_string())
