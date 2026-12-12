"""results/headline.json: the headline numbers of the study with uncertainty, read by the paper text.
usage: headline.py TABLES_DIR OUT.json   reads the tables of make_results.py / run_analysis.py / verdicts.py / e5-e7 / spillover in TABLES_DIR (a missing table is skipped).
Price summaries are over the top-30 targets of each board under the official rule (own incumbent, B = ceilings 100 points, unit = points); the CI of a mean is the union of the family and
incumbent cluster bootstraps (stats.cluster_mean_ci, 2000 draws).  Compute figures are taken from $CPU_NOTE (free text) when set."""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from stats import cluster_mean_ci
T, OUT = sys.argv[1], sys.argv[2]
NB = int(os.environ.get("NBOOT", 2000))


def rd(name):
    f = f"{T}/{name}.csv"
    return pd.read_csv(f) if os.path.exists(f) else None


def clean(x):
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)): return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.bool_,)): return bool(x)
    return x


H = dict(created=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), note="every number is produced by scripts in code/ (see code/README.md); CIs are cluster bootstraps by target family and incumbent")
b = rd("boards")
if b is not None: H["boards"] = b[["board", "snapshot", "m", "N", "n_targets"]].to_dict("records")

p = rd("price")
if p is not None:
    def block(top):
        """ceilings summary of the top-30 targets: `n_already_first` targets are already first under the rule (price 0) and are NOT in the medians/geomeans."""
        rows = []
        for (board, rule), g in top.groupby(["board", "rule"]):
            pos = g[g.feasible_depth & (g.depth_star > 0)]
            ld = np.log(pos.depth_star.values)
            est = cluster_mean_ci(ld, [pos.family, pos.incumbent_id], nboot=NB, seed=3) if len(pos) >= 3 else (np.nan,) * 4
            kf = (g.k_star / g.m).where(g.feasible)
            rows.append(dict(board=board, rule=rule, n_targets=len(g), n_already_first=int((g.depth_star == 0).sum()), n_tied_at_top=int(((g.depth_star > 0) & (g.depth_star <= 1e-3)).sum()), n_in_medians=len(pos), share_feasible=float(g.feasible_depth.mean()),
                             geomean_depth_points=float(np.exp(est[0])) if np.isfinite(est[0]) else None,
                             geomean_ci_lo=float(np.exp(est[1])) if np.isfinite(est[1]) else None, geomean_ci_hi=float(np.exp(est[2])) if np.isfinite(est[2]) else None,
                             median_depth_points=float(pos.depth_star.median()) if len(pos) else None, median_depth_points_incl_already_first=float(g.depth_star.where(g.feasible_depth).median()),
                             median_breadth_frac=float(kf.median()), median_B_star=float(g.B_star.replace(np.inf, np.nan).median()),
                             median_targeting_mult=float(g.targeting_mult.replace(np.inf, np.nan).median())))
        return rows
    H["price_top30_own_ceilings"] = block(p[(p.init_rank <= 30) & (p.incumbent == "own") & (p.B == 100.0)])
    H["price_top30_common_ceilings"] = block(p[(p.init_rank <= 30) & (p.incumbent == "common") & (p.B == 100.0)])
    H["price_top30_note"] = ("top-30 targets by the board's official rule; B = 100 points per task is the ceilings-only price (practically uncapped, headroom-limited); medians and geomeans exclude the n_already_first targets "
                             "(price 0); a target is already first under a rule when depth_star == 0 (the official rank-1 model, or a model that tops the board under that rule); n_tied_at_top counts targets tied for first whose price is the 1e-6 tie-break epsilon (they stay in the medians, at price about 0); 'common' = the target must beat the five best other models of the official rule, 'own' = every other model")
    fs = []
    for (inc, board, rule, B), g in p[(p.init_rank <= 30) & (p.B < 100.0)].groupby(["incumbent", "board", "rule", "B"]):
        ind = g.feasible_depth.astype(float).values; need = g[g.depth_star > 0]
        est = cluster_mean_ci(ind, [g.family, g.incumbent_id], nboot=NB, seed=4)
        est2 = cluster_mean_ci(need.feasible_depth.astype(float).values, [need.family, need.incumbent_id], nboot=NB, seed=4) if len(need) else (np.nan,) * 4
        fs.append(dict(incumbent=inc, board=board, rule=rule, B_points=float(B), n_targets=len(g), n_already_first=int((g.depth_star == 0).sum()), share_feasible=est[0], ci_lo=est[1], ci_hi=est[2],
                       ci_degenerate=bool(np.isfinite(est[1]) and est[1] == est[2]), n_not_first=len(need), share_feasible_among_not_first=est2[0], ci_lo_not_first=est2[1], ci_hi_not_first=est2[2]))
    H["feasible_share_by_B"] = fs
    H["feasible_share_note"] = ("share of the top-30 targets for which first place is feasible when no task may be raised by more than B points (B in 2, 5, 10, 20); already-first targets count as feasible in `share_feasible` and are left out of "
                                "`share_feasible_among_not_first`; CI = cluster bootstrap by target family and incumbent (union), 2000 draws, and is degenerate (ci_degenerate) when every target has the same outcome")
    milp = p[p.solver == "milp"]
    H["solver_gaps"] = [dict(board=bd, rule=r, n=len(g), max_opt_gap=float(g.opt_gap.max()), n_gap_gt_1e4=int((g.opt_gap > 1e-4).sum()), all_verified=bool(g.verified.all()))
                        for (bd, r), g in milp.groupby(["board", "rule"])]
s = rd("solver_check")
if s is not None: H["solver_check"] = s.to_dict("records")
v = rd("verdicts")
if v is not None: H["verdicts"] = v.to_dict("records")
for key, name in (("m_effect_fit", "m_effect_fit"), ("e6_confidence", "e6_confidence"), ("e6_topnoise", "e6_topnoise"), ("e5_summary", "e5_summary"), ("e7_margin_slice", "e7_margin_slice"),
                  ("rule_order", "rule_order"), ("units_tau", "units_tau"), ("predictors", "predictors"), ("calibration_summary", "calibration_summary"), ("spillover_matrix", "spillover_matrix")):
    d = rd(name)
    if d is not None: H[key] = d.to_dict("records")
mb = rd("m_effect_by_m")
if mb is not None:
    o = mb[(mb.regime == "ollb_free_vs_bundled") & mb.rule_pair.str.startswith("median-type")]
    H["ollb_e2_median_over_mean_type"] = o.rename(columns={"n_draws": "n_targets"}).drop(columns=["regime"]).to_dict("records")
    H["ollb_e2_note"] = ("ratio (statistic=ratio) or difference of the breadth fraction k/m, median-type (mean of median, plurality, copeland) over mean-type, per target then averaged over targets, at per-task caps of b = 1, 2, 4 sigma of the granularity "
                         "(m=6: benchmark level, m=39: sub-task level); mean-type is {mean, zmean} at m=6 and {meanh, zmean} at m=39 (rule_pair 'meanh+zmean'; 'mean+zmean (flat)' replaces meanh by the flat mean); variant 'feasible' keeps targets feasible for every rule "
                         "(n_targets, only 5 at b=1), 'inf1' counts an infeasible plan as breadth fraction 1; CI = cluster bootstrap by target family; targets already first under a rule are excluded")
sp = rd("spillover_price")
if sp is not None:
    w = sp.pivot_table(index=["board", "target", "B"], columns="variant", values="depth", aggfunc="first").reset_index()
    w = w[w.no_spillover > 0]
    H["spillover_depth_ratio"] = [dict(B=float(B), median_ratio=float((g.spillover / g.no_spillover).median()), n=len(g)) for B, g in w.groupby("B")]
if os.environ.get("CPU_NOTE"): H["compute"] = os.environ["CPU_NOTE"]
json.dump(clean(H), open(OUT, "w"), indent=1)
print("wrote", OUT, "keys:", ", ".join(H))
