"""H3'' summary (exp/e_h3conf.py): coverage / half-width of the 90% intervals around FA (Gaussian and split-conformal), ExtraTrees and kernel ridge (split-conformal),
for the random split and the temporal/family shifts, calibration `old` (random 25% of history) and `matched` (forward-chaining / leave-family-out inside the history);
and the ratio of the hybrid's measured RMSE(k) to the FA forecast (plug-in and fpe) over the k grid.  Unit = (rep, fold); CIs: bootstrap over units.
python exp/analyze_h3conf.py -> results/H3conf/{coverage,ratio}.csv"""
import glob
import numpy as np, pandas as pd
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/H3conf/*/h3conf_*_rep*.parquet'))], ignore_index=True)
D = D[D.rmse.notna()].copy()    # k >= N (A2 has N=30): no unobserved benchmark
D['unit'] = D.rep.astype(str) + '_' + D.fold.astype(str)
rng = np.random.default_rng(0)


def ci(x, B=2000):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) == 0: return np.nan, np.nan, np.nan
    b = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return x.mean(), *np.percentile(b, [2.5, 97.5])


rows = []
for (st, sp, k, me), g in D.groupby(['setting', 'split', 'k', 'method']):
    rules = [('conformal_old', 'cov_old', 'q_old')]
    if sp != 'random': rules.append(('conformal_matched', 'cov_matched', 'q_matched'))
    if me == 'fa': rules.append(('gauss', 'cov_gauss', 'width_gauss'))
    for nm, cc, wc in rules:
        m, lo, hi = ci(g[cc]); w, wlo, whi = ci(g[wc])
        rows.append(dict(matrix=st, split=sp, k=k, method=me, rule=nm, nominal=0.9, coverage=m, cov_lo=lo, cov_hi=hi, halfwidth=w, w_lo=wlo, w_hi=whi,
                         rmse=g.rmse.mean(), n_units=len(g)))
C = pd.DataFrame(rows); C.to_csv('results/H3conf/coverage.csv', index=False)

# ratio of measured hybrid RMSE to the FA forecasts, per unit then averaged (ratio of unit means with bootstrap over units)
F = D[D.method == 'fa'].set_index(['setting', 'split', 'rep', 'fold', 'k'])
rows = []
for me in ('extratrees', 'kernelridge'):
    H = D[D.method == me].set_index(['setting', 'split', 'rep', 'fold', 'k'])
    J = H[['rmse', 'q_old', 'q_matched']].join(F[['rmse', 'plugin_rmse', 'fpe_rmse', 'q_old', 'q_matched']], rsuffix='_fa').reset_index()
    for (st, sp, k), g in J.groupby(['setting', 'split', 'k']):
        n = len(g); out = dict(matrix=st, split=sp, k=k, method=me, n_units=n)
        for nm, num, den in (('measured_over_fa_measured', 'rmse', 'rmse_fa'), ('measured_over_fa_plugin', 'rmse', 'plugin_rmse'), ('measured_over_fa_fpe', 'rmse', 'fpe_rmse'),
                             ('halfwidth_over_fa_halfwidth', 'q_old', 'q_old_fa')):
            r_ = g[num].values / g[den].values
            m, lo, hi = ci(r_); out[nm] = m; out[nm + '_lo'] = lo; out[nm + '_hi'] = hi
        # ratio of the means (what a single multiplicative constant would be fitted on)
        out['rmse_hybrid'] = g.rmse.mean(); out['rmse_fa'] = g.rmse_fa.mean(); out['fpe_fa'] = g.fpe_rmse.mean()
        rows.append(out)
R = pd.DataFrame(rows); R.to_csv('results/H3conf/ratio.csv', index=False)
# T2 (idea-repo method_and_theory 3d): forecast of the FA error(k) from the held-out calibration models' residuals (rmse_cal_old: 25% of the history, scored by the proper-train fit)
# in place of the fitted psi-hat; gap = (forecast - measured) / measured on the test models, FA, per unit
rows = []
for (st, sp, k), g in D[D.method == 'fa'].groupby(['setting', 'split', 'k']):
    out = dict(matrix=st, split=sp, k=k, n_units=len(g), measured=g.rmse.mean(), plugin=g.plugin_rmse.mean(), fpe=g.fpe_rmse.mean(), t2_calibration=g.rmse_cal_old.mean())
    for nm, col in (('plugin', 'plugin_rmse'), ('fpe', 'fpe_rmse'), ('t2', 'rmse_cal_old')):
        m, lo, hi = ci((g[col] - g.rmse) / g.rmse); out[f'gap_{nm}'] = m; out[f'gap_{nm}_lo'] = lo; out[f'gap_{nm}_hi'] = hi
    rows.append(out)
T2 = pd.DataFrame(rows); T2.to_csv('results/H3conf/t2_forecast.csv', index=False)
pd.set_option('display.width', 250)
print(C[C.k.isin([3, 8, 12])].round(3).to_string())
print(R[['matrix', 'split', 'k', 'method', 'measured_over_fa_measured', 'measured_over_fa_fpe', 'halfwidth_over_fa_halfwidth']].round(3).to_string())
print(T2[['matrix','split','k','measured','gap_plugin','gap_fpe','gap_t2']].round(3).to_string())
for src, dst in (('coverage', 'h3conf_coverage'), ('ratio', 'h3conf_ratio'), ('t2_forecast', 't2_forecast')):
    pd.read_csv(f'results/H3conf/{src}.csv').to_csv(f'figdata/{dst}.csv', index=False)
