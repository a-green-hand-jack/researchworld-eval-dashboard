"""Absolute cost of first place under the board's own rule (mean) by initial-rank band, Open LLM (census of 4496 targets; HELM: 78 targets).
Raw unit: board-average points = C1_raw / m (a board-mean point is m task points; HELM scores are accuracies in 0-1, so 0.12 is 12 percentage points); FTE: unit fte, linear effort map, no per-task cap.  Median and 10th-90th percentiles per band, feasible targets with initial rank >= 2.
python3 code/scripts/106_cost_by_band.py BOARD CASES.parquet OUT.csv"""
import sys, numpy as np, pandas as pd
board, fn, out = sys.argv[1:4]; d = pd.read_parquet(fn); b = d[(d.rule_name == 'mean') & (d.variant == 'base') & (d.init_rank_board > 1) & np.isfinite(d.C1)]
m = int(d.m_tasks.iloc[0]); bands = [(2, 11), (12, 101), (102, 1001), (1002, 10**6)] if board == 'oll' else [(2, 11), (12, 40), (41, 10**6)]
rows = []
for name, sub, div in (('board-average points', b[(b.unit == 'raw')], m), ('FTE', b[(b.unit == 'fte') & (b.effort_map == 'linear') & np.isinf(b.cap_fte)], 1.0)):
    if len(sub) == 0: continue
    for lo, hi in bands + [(2, 10**6)]:
        x = sub[(sub.init_rank_board >= lo) & (sub.init_rank_board <= hi)].C1 / div
        if len(x): rows.append(dict(board=board, unit=name, rank_lo=lo, rank_hi=min(hi, int(d.n_models.iloc[0])), n=len(x), median=x.median(), p10=x.quantile(.1), p90=x.quantile(.9)))
pd.DataFrame(rows).round(3).to_csv(out, index=False); print(pd.DataFrame(rows).round(2).to_string())
