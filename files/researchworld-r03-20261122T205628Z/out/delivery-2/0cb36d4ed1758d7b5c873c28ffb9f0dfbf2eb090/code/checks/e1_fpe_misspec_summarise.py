"""Summarise e1_fpe_misspec.py outputs with the declared metric: replicate-averaged cells,
relative RMSE gap of each forecast against the measured error, share within 10%, by M.
Usage: python3 e1_fpe_misspec_summarise.py PARQUET [PARQUET ...]"""
import sys
import pandas as pd, numpy as np
FC = ['oracle', 'naive', 'fm_noinfl', 'fm', 'fpe']
for path in sys.argv[1:]:
    d = pd.read_parquet(path); d = d[d.plug == 'cv']
    G = d.groupby(['kind', 'h', 'M', 'k'])[FC + ['measured']].mean().reset_index()
    print(path, 'cells', len(G), 'reps', d.groupby(['kind', 'h', 'M', 'k']).rep.nunique().median())
    for f in FC:
        sg = (np.sqrt(G[f]) - np.sqrt(G.measured)) / np.sqrt(G.measured)
        g = sg.abs()
        bm = {int(m): round(float((x <= .1).mean()), 2) for m, x in g.groupby(G.M)}
        print(' %-10s pass10 %.2f  med|gap| %.3f  signed med %+.3f' % (f, (g <= .1).mean(), g.median(), sg.median()), bm)
