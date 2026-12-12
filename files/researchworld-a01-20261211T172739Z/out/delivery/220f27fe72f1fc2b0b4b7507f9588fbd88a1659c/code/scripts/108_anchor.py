"""Absolute anchors under the board's own rule (mean, linear map, no cap): median cost-to-first C1 by initial-rank stratum and unit, with the conversion of the raw unit to points of board average (Open LLM: raw / m, scores are in points; HELM: 100 raw / m, raw is a sum of accuracies in [0, 1]).
python3 code/scripts/108_anchor.py BOARD CASES.parquet OUT.csv"""
import sys, numpy as np, pandas as pd
board, cf, out = sys.argv[1:4]; D = pd.read_parquet(cf)
for c in ('rule_name', 'unit', 'effort_map', 'variant'): D[c] = D[c].astype(str)
D['cap_fte'] = D.cap_fte.fillna(np.inf); D = D[(D.variant == 'base') & (D.effort_map == 'linear') & (D.rule_name == 'mean') & np.isinf(D.cap_fte) & (D.target >= 1)]
m = int(D.m_tasks.iloc[0]); S = [(2, 11), (2, 50), (51, 200), (201, 1000), (1001, 2500), (2501, 5000)] if board == 'oll' else [(2, 11), (2, 20), (21, 40), (41, 80)]
rows = []
for unit, g in D.groupby('unit'):
    for lab, (a, b) in [('all targets', (2, 10 ** 9))] + [(f'ranks {a}-{b}', (a, b)) for a, b in S]:
        x = g[g.init_rank_board.between(a, b)]
        if len(x) == 0: continue
        c = x.C1.values; fin = c[np.isfinite(c)]
        rows.append(dict(board=board, rule='mean', unit=unit, stratum=lab, n_targets=len(x), finite_share=float(np.isfinite(c).mean()), median_C1=float(np.median(fin)), q25=float(np.quantile(fin, .25)), q75=float(np.quantile(fin, .75)),
                         points_of_board_average=float(np.median(fin)) * (1 if board == 'oll' else 100) / m if unit == 'raw' else np.nan, m_tasks=m))
pd.DataFrame(rows).to_csv(out, index=False); print(pd.DataFrame(rows).query("unit in ['raw','fte']").round(2).to_string())
