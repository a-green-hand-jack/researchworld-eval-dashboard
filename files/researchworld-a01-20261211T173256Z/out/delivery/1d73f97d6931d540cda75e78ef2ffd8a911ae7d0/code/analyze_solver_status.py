"""Solver audit for E1: were all MILP solves proven optimal / proven infeasible, and do the audited reruns reproduce the delivered numbers?
Usage: analyze_solver_status.py OUT_CSV BOARD:ORIGINAL_CSV:AUDIT_CSV [...]
The audit CSVs come from run_e1.py (it logs, per row, the HiGHS status of every MILP solve in price() and bstar()).  Per board x rule:
  rows, milp_solves (price + bstar), not_optimal (time limit or other status: solves not proven optimal/infeasible), limit_no_solution (time limit without an
  incumbent, which the code would read as infeasible), rows_gap_gt_1e6 (rows with a reported relative MIP gap > 1e-6) and the largest depth_min among them
  (a large relative gap at an optimum of a few 1e-6 points is HiGHS's absolute gap tolerance, not a loose solution), and reproduction of the original CSV:
  rows_matched, max |depth_min diff|, max |depth_kstar diff|, max |bstar diff|, feas/kstar mismatches."""
import sys
import numpy as np, pandas as pd

rows = []
for spec in sys.argv[2:]:
    board, orig, aud = spec.split(":"); o = pd.read_csv(orig); a = pd.read_csv(aud)
    key = ["target", "rule", "B"]; m = a.merge(o, on=key, suffixes=("", "_o"))
    for rule, g in a.groupby("rule"):
        h = m[m.rule == rule]; gg = g[g.milp_maxgap > 1e-6]
        def dif(c): return float(np.nanmax(np.abs(h[c] - h[c + "_o"]))) if len(h) else np.nan
        rows.append(dict(board=board, rule=rule, rows=len(g), milp_solves=int(g.milp_n.sum() + g.bstar_milp_n.sum()), not_optimal=int(g.milp_notopt.sum() + g.bstar_milp_notopt.sum()),
                         limit_no_solution=int(g.milp_limit_nosol.sum()), rows_gap_gt_1e6=len(gg), max_depth_min_where_gap_gt_1e6=float(gg.depth_min.max()) if len(gg) else np.nan,
                         rows_matched=len(h), max_diff_depth_min=dif("depth_min"), max_diff_depth_kstar=dif("depth_kstar"), max_diff_bstar=dif("bstar"),
                         feas_mismatch=int((h.feas.astype(bool) != h.feas_o.astype(bool)).sum()), kstar_mismatch=int((h.kstar.fillna(-1) != h.kstar_o.fillna(-1)).sum())))
t = pd.DataFrame(rows); t.to_csv(sys.argv[1], index=False); print(t.to_string())
