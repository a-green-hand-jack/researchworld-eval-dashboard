"""Fixed-target-set check: selector vs random across the whole k grid, target = a fixed random half of the benchmarks per split (S from the other half).
python3 -I exp/analyze_fixt.py A1 A2 -> results/fixT_curves.csv, results/fixT_paired.csv (BH over all rows; exploratory)"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd, analysis as A
cur, pr = [], []
for m in sys.argv[1:]:
    pm = A.per_model(A.load(f'results/{m}_fixT')); cells = set(zip(pm.selector, pm.method)); ks = sorted(pm.k.unique())
    for s, me in sorted(cells):
        c = A.curve(pm, s, me, 'mse', rmse=True); c['matrix'] = m; c['selector'] = s; c['method'] = me; cur.append(c)
    for s in ('greedyA', 'greedyAT', 'greedyAcomp', 'cluster', 'fwdreg', 'pivqr', 'leverage', 'central'):
        if (s, 'fa') in cells:
            t = A.paired(pm, (s, 'fa'), ('random', 'fa'), 'mse', ks=ks); t['comparison'] = f'{s}+fa vs random+fa'; t['matrix'] = m; pr.append(t)
    if ('greedyGauss', 'gcov') in cells:
        t = A.paired(pm, ('greedyGauss', 'gcov'), ('random', 'gcov'), 'mse', ks=ks); t['comparison'] = 'greedyGauss+gcov vs random+gcov'; t['matrix'] = m; pr.append(t)
    for s in ('greedyA', 'greedyAcomp'):
        if (s, 'fa') in cells and ('greedyAT', 'fa') in cells:
            t = A.paired(pm, ('greedyAT', 'fa'), (s, 'fa'), 'mse', ks=ks); t['comparison'] = f'greedyAT+fa vs {s}+fa'; t['matrix'] = m; pr.append(t)
    for o in ('cluster', 'fwdreg', 'pivqr'):
        if (o, 'fa') in cells:
            t = A.paired(pm, ('greedyAcomp', 'fa'), (o, 'fa'), 'mse', ks=ks); t['comparison'] = f'greedyAcomp+fa vs {o}+fa'; t['matrix'] = m; pr.append(t)
C = pd.concat(cur); C.to_csv('results/fixT_curves.csv', index=False)
P = pd.concat(pr, ignore_index=True)
# BH over all rows
p = P.p.values; o = np.argsort(p); q = np.empty(len(p)); n = len(p)
q[o] = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]; P['p_bh'] = np.minimum(q, 1)
P.to_csv('results/fixT_paired.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
for m in sys.argv[1:]:
    x = C[(C.matrix == m) & (C.method.isin(['fa'])) ].pivot_table(index='selector', columns='k', values='est'); print(m, 'RMSE on the fixed target (FA)'); print(x.round(3).to_string())
    q_ = P[(P.matrix == m) & P.comparison.str.contains('vs random')]
    print(m, 'paired MSE diff vs random'); print(q_.pivot_table(index='comparison', columns='k', values='diff').round(3).to_string())
    print(q_.pivot_table(index='comparison', columns='k', values='p_bh').round(3).to_string())
