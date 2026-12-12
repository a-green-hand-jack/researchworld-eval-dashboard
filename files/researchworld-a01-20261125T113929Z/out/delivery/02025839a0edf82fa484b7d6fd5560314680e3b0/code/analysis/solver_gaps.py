"""How close each reported cost is to the optimum: per (board, rule, space) the proven relative gap (cost - lower bound)/lower bound.
(gap = 1, bound 0, is capped at 99 in the relative form.) Lower bound = dual bound (Lagrangian / DP rows) or MILP dual bound (ordinal rows, gap = (cost - bound)/cost). Rows solved in closed form or by the
exact greedy have no gap (exact). For DP-refined rows `grid_gap` is the DP bracket (upper - lower) of the grid problem.
Writes results/tables/solver_gaps.csv and, split by gamma (and cost space), solver_gaps_by_gamma.csv: where a non-zero gap arises, e.g. for the mean rule only in logit space at gamma=1."""
import sys
import numpy as np, pandas as pd
from common import *

d = results("main")
d = d[np.isfinite(d.cost)].copy()
d["gap"] = d.mip_gap.astype(float)
d["cost_rel_gap"] = np.where(d.rule.isin(["borda", "copeland"]), d.gap / (1 - d.gap.clip(upper=0.99)), d.gap)   # to (cost-bound)/bound
d["grid_gap"] = (d.cost - d.cost_grid_lo) / d.cost_grid_lo if "cost_grid_lo" in d else np.nan
d["tiny"] = d.cost < 1e-3       # absolute MILP tolerance (1e-6) dominates the relative gap when the cost itself is that small
d["timeout"] = d.rule.isin(["borda", "copeland"]) & (d.seconds >= 299)
rows = []
for (b, sp, rule), g in d.groupby(["board", "space", "rule"]):
    has = g.gap.notna()
    x = g[has]
    rows.append(dict(board=b, space=sp, rule=rule, n_rows=len(g), n_with_gap=int(has.sum()),
                     exact_share=float(1 - has.mean()),
                     refined_share=float(g.refined.astype(bool).mean()) if "refined" in g else 0.0,
                     gap_median=float(x.cost_rel_gap.median()) if len(x) else np.nan,
                     gap_p95=float(x.cost_rel_gap.quantile(.95)) if len(x) else np.nan,
                     gap_max=float(x.cost_rel_gap.max()) if len(x) else np.nan,
                     share_gap_gt_1pct=float((x.cost_rel_gap > .01).mean()) if len(x) else np.nan,
                     share_gap_gt_1pct_cost_ge_1e3=float((x[~x.tiny].cost_rel_gap > .01).mean()) if len(x[~x.tiny]) else np.nan,
                     share_milp_timeout=float(g.timeout.mean()),
                     grid_gap_p95=float(g.grid_gap.quantile(.95)) if g.grid_gap.notna().any() else np.nan,
                     grid_gap_max=float(g.grid_gap.max()) if g.grid_gap.notna().any() else np.nan))
T = pd.DataFrame(rows)
T.to_csv(f"{ROOT}/results/tables/solver_gaps.csv", index=False)
x = d[d.gap.notna()]
G = x.groupby(["board", "space", "rule", "gamma"]).agg(n_rows=("cost", "size"), gap_median=("cost_rel_gap", "median"), gap_max=("cost_rel_gap", "max"),
                                                        n_gap_gt_1pct=("cost_rel_gap", lambda v: int((v > .01).sum()))).reset_index()
G.to_csv(f"{ROOT}/results/tables/solver_gaps_by_gamma.csv", index=False)
pd.set_option("display.width", 250)
print(T[T.n_with_gap > 0].round(4).to_string())
