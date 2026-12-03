"""E7 summary: RMSE (FA inference) of random / greedyA / greedyAcomp / history-mean per k, and selection-vs-random paired rows (reads results/<M>/curves.csv, primary.csv)."""
import sys, numpy as np, pandas as pd
ms = sys.argv[1:] or ['HELMMMLU', 'HELMLITE', 'LIVEBENCH', 'OLMB6', 'OLMB40']
rows = []
for m in ms:
    c = pd.read_csv(f'results/{m}/curves.csv'); c = c[c.metric == 'mse']
    for (sel, meth), g in c.groupby(['selector', 'method']):
        if (sel, meth) in [('random', 'fa'), ('greedyA', 'fa'), ('greedyAcomp', 'fa'), ('random', 'mean'), ('greedyAcomp', 'mean'), ('greedyGauss', 'gcov')] or meth == 'mean':
            for _, r in g.iterrows():
                rows.append((m, sel, meth, int(r.k), np.sqrt(r.est), np.sqrt(max(r.lo, 0)), np.sqrt(r.hi), int(r.n_models)))
d = pd.DataFrame(rows, columns=['matrix', 'selector', 'method', 'k', 'rmse', 'rmse_lo', 'rmse_hi', 'n_models'])
d.to_csv('results/E7_curves_summary.csv', index=False)
pd.set_option('display.width', 250)
for m in ms:
    x = d[(d.matrix == m) & (d.method != 'gcov')].pivot_table(index='k', columns=['selector', 'method'], values='rmse')
    print(m); print(x.round(3).to_string())
