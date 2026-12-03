"""H5' (post-hoc): pass fractions of the d3 forecast beside oracle/naive/fm per grid (g1 E1 grid, g2 other spectra, g3 other N), PER M (never pooled),
at the pre-declared 10% RMSE tolerance on rep-averaged cells (as exp/analyze_e1.py); failing cells; signed gap by k and by M.
python exp/analyze_e1d3.py  -> results/E1d3/{cells.csv,summary.json,failing.csv}"""
import glob, json
import numpy as np, pandas as pd
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/E1d3/d3_*.parquet'))], ignore_index=True)
FC = ['oracle', 'naive', 'fm', 'd3']
cell = ['grid', 'kind', 'N', 'h', 'M', 'k', 'plug']
G = D.groupby(cell)[FC + ['measured', 'qk', 'mean_pred']].mean().reset_index()
G = G.merge(D.groupby(cell).rep.nunique().rename('n_rep').reset_index())
for f in FC:
    G['sgap_' + f] = (np.sqrt(G[f]) - np.sqrt(G.measured)) / np.sqrt(G.measured)
    G['gap_' + f] = G['sgap_' + f].abs()
G.to_csv('results/E1d3/cells.csv', index=False)
summ = {}
for plug in ('cv', 'true_r'):
    for grid, g in G[G.plug == plug].groupby('grid'):
        e = {}
        for f in FC:
            e[f] = dict(pass10_by_M={int(m): float((x['gap_' + f] <= 0.10).mean()) for m, x in g.groupby('M')},
                        pass10_all=float((g['gap_' + f] <= 0.10).mean()),
                        pass10_by_kind={kk: float((x['gap_' + f] <= 0.10).mean()) for kk, x in g.groupby('kind')},
                        mean_signed_by_M={int(m): float(x['sgap_' + f].mean()) for m, x in g.groupby('M')},
                        mean_signed_by_k={int(k): float(x['sgap_' + f].mean()) for k, x in g.groupby('k')},
                        max_gap=float(g['gap_' + f].max()), n_cells=len(g))
        summ[f'{grid}/{plug}'] = e
G[(G.gap_d3 > 0.10)].sort_values('gap_d3', ascending=False).to_csv('results/E1d3/failing.csv', index=False)
json.dump(summ, open('results/E1d3/summary.json', 'w'), indent=1)
for key, e in summ.items():
    print(key, 'cells', e['d3']['n_cells'])
    for f in FC:
        print('  %-7s all %.3f  byM %s  max %.3f' % (f, e[f]['pass10_all'], {m: round(v, 2) for m, v in e[f]['pass10_by_M'].items()}, e[f]['max_gap']))
print(len(D), 'rows; reps/cell', G.n_rep.min(), G.n_rep.max())
