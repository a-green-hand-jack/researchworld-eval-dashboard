"""results/conditions.csv (error at k=3,5,10 per condition) and results/conditions_kstar.csv (k*_eps per condition) for Fig 5 / Tab 4.
usage: python -m src.export_conditions OUT_DIR --spec 'axis|level|matrix|SUM_DIR' [--spec ...] [--synth SYNTH_DIR]
Real-matrix specs read curve_mse_z.csv and kstar.csv (random selection and greedyA, ppca and ridge arms); --synth adds rank and noise levels from the synthetic check."""
import os, argparse
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--spec', action='append', default=[]); ap.add_argument('--synth')
a = ap.parse_args()
KS = (3, 5, 10)
rows, krows = [], []
for spec in a.spec:
    axis, level, matrix, sm = spec.split('|')
    c = pd.read_csv(os.path.join(sm, 'curve_mse_z.csv')); k = pd.read_csv(os.path.join(sm, 'kstar.csv'))
    floor = k.floor.dropna().iloc[0]
    for r in c[c.k.isin(KS) & c.arm.isin(['ppca', 'ridge', 'colmean']) & c.sel.isin(['random', 'greedyA'])].itertuples():
        rows.append(dict(condition_axis=axis, level=level, matrix=matrix, selection=r.sel, inference=r.arm, k=r.k, err_mean=r.mean, ci_lo=r.lo, ci_hi=r.hi,
                         floor_hist=floor, excess_over_floor=r.mean - floor))
    for r in k[(k.sel == 'random') & (k.arm == 'ppca') & (k.metric == 'mse_z')].itertuples():
        krows.append(dict(condition_axis=axis, level=level, matrix=matrix, selection='random', inference='ppca', metric='per_bench', floor_type=r.floor_type, eps=r.eps, kstar_real=r.k_real, ci_lo=r.k_lo, ci_hi=r.k_hi,
                          frac_not_reached=r.frac_not_reached, kstar_pred=r.k_pred, status='ok' if np.isfinite(r.k_real) else 'not_reached', err_at_kmax=r.E_at_kmax))
if a.synth:
    s = pd.read_csv(os.path.join(a.synth, 'law_pred_synthetic.csv')); ks = pd.read_csv(os.path.join(a.synth, 'kstar_synthetic.csv'))
    for sp in ('clean', 'tail'):
        for axis, sel in (('rank', lambda d: (d.sigma2 == 0.2)), ('noise', lambda d: (d.r == 4) if sp == 'clean' else (d.r == 16))):
            d = s[(s.spectrum == sp) & sel(s)]
            for (r, s2), g in d.groupby(['r', 'sigma2']):
                lvl = f'r={r}' if axis == 'rank' else f'sigma2={s2}'
                for kk in KS:
                    h = g[g.k == kk]
                    if len(h):
                        h = h.iloc[0]
                        rows.append(dict(condition_axis=axis, level=lvl, matrix=f'synthetic_{sp}', selection='random', inference='ppca_known', k=kk, err_mean=h.E_sim,
                                         ci_lo=h.E_sim_lo, ci_hi=h.E_sim_hi, floor_hist=h.F, excess_over_floor=h.E_sim - h.F))
            q = ks[(ks.spectrum == sp) & sel(ks)]
            for r in q.itertuples():
                lvl = f'r={r.r}' if axis == 'rank' else f'sigma2={r.sigma2}'
                krows.append(dict(condition_axis=axis, level=lvl, matrix=f'synthetic_{sp}', selection='random', inference='ppca_known', metric='per_bench', floor_type='known_sigma2', eps=r.eps, kstar_real=r.k_sim_median,
                                  ci_lo=r.k_sim_min, ci_hi=r.k_sim_max, frac_not_reached=np.nan, kstar_pred=r.k_exact_median,
                                  status='ok' if np.isfinite(r.k_sim_median) else 'not_reached', err_at_kmax=np.nan))
pd.DataFrame(rows).to_csv(os.path.join(a.out, 'conditions.csv'), index=False)
pd.DataFrame(krows).to_csv(os.path.join(a.out, 'conditions_kstar.csv'), index=False)
print(len(rows), len(krows))
