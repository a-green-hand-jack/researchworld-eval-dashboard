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
    top = p[(p.init_rank <= 30) & (p.incumbent == "own") & (p.B == 100.0)]
    rows = []
    for (board, rule), g in top.groupby(["board", "rule"]):
        pos = g[g.feasible_depth & (g.depth_star > 0)]
        ld = np.log(pos.depth_star.values)
        est = cluster_mean_ci(ld, [pos.family, pos.incumbent_id], nboot=NB, seed=3) if len(pos) >= 3 else (np.nan,) * 4
        kf = (g.k_star / g.m).where(g.feasible)
        est2 = cluster_mean_ci(np.log(pos.depth_star_per_task.values), [pos.family, pos.incumbent_id], nboot=NB, seed=3) if len(pos) >= 3 else (np.nan,) * 4
        rows.append(dict(board=board, rule=rule, n_targets=len(g), share_feasible=float(g.feasible_depth.mean()),
                         geomean_depth_per_task_points=float(np.exp(est2[0])) if np.isfinite(est2[0]) else None, geomean_per_task_ci_lo=float(np.exp(est2[1])) if np.isfinite(est2[1]) else None,
                         geomean_per_task_ci_hi=float(np.exp(est2[2])) if np.isfinite(est2[2]) else None, median_depth_per_task_points=float(pos.depth_star_per_task.median()) if len(pos) else None, m=int(g.m.iloc[0]), geomean_depth_points=float(np.exp(est[0])) if np.isfinite(est[0]) else None,
                         geomean_ci_lo=float(np.exp(est[1])) if np.isfinite(est[1]) else None, geomean_ci_hi=float(np.exp(est[2])) if np.isfinite(est[2]) else None,
                         median_depth_points=float(pos.depth_star.median()) if len(pos) else None, median_breadth_frac=float(kf.median()), median_B_star=float(g.B_star.replace(np.inf, np.nan).median()),
                         median_targeting_mult=float(g.targeting_mult.replace(np.inf, np.nan).median())))
    H["price_top30_own_ceilings"] = rows
    milp = p[p.solver == "milp"]
    H["solver_gaps"] = [dict(board=bd, rule=r, n=len(g), max_opt_gap=float(g.opt_gap.max()), n_gap_gt_1e4=int((g.opt_gap > 1e-4).sum()), all_verified=bool(g.verified.all()))
                        for (bd, r), g in milp.groupby(["board", "rule"])]
s = rd("solver_check")
if s is not None: H["solver_check"] = s.to_dict("records")
v = rd("verdicts")
if v is not None: H["verdicts"] = v.to_dict("records")
for key, name in (("m_effect_fit", "m_effect_fit"), ("e6_confidence", "e6_confidence"), ("e6_topnoise", "e6_topnoise"), ("e5_summary", "e5_summary"), ("e7_margin_slice", "e7_margin_slice"),
                  ("rule_order", "rule_order"), ("units_tau", "units_tau"), ("predictors", "predictors"), ("calibration_summary", "calibration_summary"), ("nsub_r1", "nsub_r1"), ("spillover_matrix", "spillover_matrix")):
    d = rd(name)
    if d is not None: H[key] = d.to_dict("records")
sp = rd("spillover_price")
if sp is not None:
    w = sp.pivot_table(index=["board", "target", "B"], columns="variant", values="depth", aggfunc="first").reset_index()
    w = w[w.no_spillover > 0]
    H["spillover_depth_ratio"] = [dict(B=float(B), median_ratio=float((g.spillover / g.no_spillover).median()), n=len(g)) for B, g in w.groupby("B")]
if os.environ.get("CPU_NOTE"): H["compute"] = os.environ["CPU_NOTE"]
json.dump(clean(H), open(OUT, "w"), indent=1)
print("wrote", OUT, "keys:", ", ".join(H))
