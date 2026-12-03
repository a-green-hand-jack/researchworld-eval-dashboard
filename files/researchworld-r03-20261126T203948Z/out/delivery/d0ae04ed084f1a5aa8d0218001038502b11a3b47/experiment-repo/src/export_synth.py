"""Synthetic law check -> results/law_pred_synthetic.csv, results/kstar_synthetic.csv.
usage: python -m src.export_synth SYNTH_DIR OUT_DIR   (lo/hi are the min/max over the replicate matrices)"""
import sys, os
import numpy as np, pandas as pd

d = pd.read_parquet(os.path.join(sys.argv[1], 'synthetic_law.parquet'))
nrep = d.groupby(['kind', 'r', 's2']).rep.nunique()
d['d_k'] = (d.closed - d.F) * d.k / d.s2
cols = dict(sim='E_sim', exact='E_pred_exact', closed='E_pred_closed', closed_int='E_pred_closed_int', closed_fit='E_pred_closed_fit',
            pred_fit='E_pred_fit', real_fit='E_real_fit', ols='E_ols', simagg='Eagg_sim', exactagg='Eagg_pred_exact', closedagg='Eagg_pred_closed')
g = d.groupby(['kind', 'r', 's2', 'k'])
out = g[['F', 'Fagg', 'd_k']].mean()
for c, n in cols.items():
    out[n] = g[c].mean()
out['E_sim_lo'] = g.sim.min(); out['E_sim_hi'] = g.sim.max()
out['E_ols_median'] = g.ols.median()
out = out.reset_index().rename(columns={'kind': 'spectrum', 's2': 'sigma2'})
out.insert(0, 'matrix', 'synthetic')
out['n_replicates'] = [int(nrep[(a, b, c)]) for a, b, c in zip(out.spectrum, out.r, out.sigma2)]
os.makedirs(sys.argv[2], exist_ok=True)
out.to_csv(os.path.join(sys.argv[2], 'law_pred_synthetic.csv'), index=False)
k = pd.read_parquet(os.path.join(sys.argv[1], 'synthetic_kstar.parquet'))
k = k.rename(columns={'kind': 'spectrum', 's2': 'sigma2'})
k.to_csv(os.path.join(sys.argv[2], 'kstar_synthetic_per_replicate.csv'), index=False)
sm = k.groupby(['spectrum', 'r', 'sigma2', 'eps'])[[c for c in k.columns if c.startswith('k_')]].agg(['median', 'min', 'max'])
sm.columns = ['_'.join(c) for c in sm.columns]; sm['n_replicates'] = k.groupby(['spectrum', 'r', 'sigma2', 'eps']).rep.nunique()
sm.reset_index().to_csv(os.path.join(sys.argv[2], 'kstar_synthetic.csv'), index=False)
print(len(out), len(sm))
