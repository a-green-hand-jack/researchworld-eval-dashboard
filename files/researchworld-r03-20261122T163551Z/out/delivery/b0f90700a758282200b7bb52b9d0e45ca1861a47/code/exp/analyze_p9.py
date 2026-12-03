"""P9 (post-pilot, requested by idea-repo#5 / story-repo#6): greedyAcomp vs cluster, pivqr, leverage, central, fwdreg, all with FA inference,
on the matrices that ran every selector (A1, A2), k = 3, 8, 20, paired over held-out models; Holm over the whole family (all matrices).
python3 -I exp/analyze_p9.py  ->  results/P9_paired.csv, figdata/p9_paired.csv"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import pandas as pd, analysis as A
rows = []
for m in ['A1', 'A2']:
    pm = A.per_model(A.load(f'results/{m}')); cells = set(zip(pm.selector, pm.method))
    for o in ('cluster', 'pivqr', 'leverage', 'central', 'fwdreg'):
        if (o, 'fa') in cells:
            t = A.paired(pm, ('greedyAcomp', 'fa'), (o, 'fa'), 'mse', ks=[3, 8, 20]); t['comparison'] = f'greedyAcomp vs {o} (FA)'; t['matrix'] = m; rows.append(t)
P = pd.concat(rows, ignore_index=True); P['p_holm'] = A.holm(P.p.values); P['family'] = 'P9 post-pilot'
P = P[['family', 'matrix', 'comparison', 'k', 'diff', 'rel', 'lo', 'hi', 'p', 'p_holm', 'n_models']]
P.to_csv('results/P9_paired.csv', index=False)
pd.set_option('display.width', 200); print(P.round(4).to_string())
