"""H4' summary (shift-matched split-conformal, exp/e6b_shiftconf.py): per (matrix, split, k) mean over units (rep x fold) of the coverage of the
pooled target intervals and their half-width, for the model-based Gaussian interval, the E6 calibration (old: random 25% of history), and the shift-matched
calibration (temporal: fc, fcw; family: lfo).  Stopping rule: smallest k with the conformal 90% quantile of per-model RMSE <= tol (conformal_q), vs the
empirical k (fraction of test models with RMSE <= tol is >= 0.9).  python exp/analyze_e6b.py -> results/E6b/{coverage,stopping}.csv"""
import glob, json
import numpy as np, pandas as pd
KCEN = 60; EPS = (0.5, 0.6, 0.7)
D = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for f in sorted(glob.glob('results/E6b/*/e6b_*_rep*.parquet'))], ignore_index=True)
MF = sorted(glob.glob('results/E6/*/e6meta_*_rep*.csv'))     # fit size and rank per split (exp/e6_meta.py) -> fpe-corrected predicted RMSE
if MF:
    meta = pd.concat([pd.read_csv(f) for f in MF])
    D = D.merge(meta[['setting', 'rep', 'split', 'fold', 'M_eff', 'r']], on=['setting', 'rep', 'split', 'fold'], how='left')
    p_ = D.r + 1; D['pred_rmse_fpe'] = np.where(D.M_eff > p_, D.pred_rmse * np.sqrt((D.M_eff + p_) / (D.M_eff - p_)), np.nan)
else:
    D['pred_rmse_fpe'] = np.nan
D['unit'] = D.rep.astype(str) + '_' + D.split + '_' + D.fold.astype(str)
rng = np.random.default_rng(0)


def ci(x, B=2000):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) == 0: return np.nan, np.nan, np.nan
    b = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return x.mean(), *np.percentile(b, [2.5, 97.5])


rows = []
for (st, sp, k), g in D.groupby(['setting', 'split', 'k']):
    rules = [('gauss', 'cov_gauss', 'width_gauss'), ('conformal_old', 'cov_conf_old', 'q_tgt_old')]
    rules += [(nm, f'cov_conf_{nm}', f'q_tgt_{nm}') for nm in (('fc', 'fcw') if sp == 'temporal' else ('lfo',))]
    for nm, cc, wc in rules:
        m, lo, hi = ci(g[cc].values); w, wlo, whi = ci(g[wc].values)
        rows.append(dict(matrix=st, split=sp, k=k, rule=nm, nominal=0.9, coverage=m, cov_lo=lo, cov_hi=hi, halfwidth=w, w_lo=wlo, w_hi=whi,
                         rmse=g.test_rmse_mean.mean(), n_units=len(g)))
C = pd.DataFrame(rows); C.to_csv('results/E6b/coverage.csv', index=False)


def kstar(g, col, op, thr):
    g = g.sort_values('k'); ok = g[op(g[col].values, thr)]
    return int(ok.k.iloc[0]) if len(ok) else KCEN


units = []
for (st, sp, u), g in D.groupby(['setting', 'split', 'unit']):
    for e in EPS:
        fb = g.assign(fb=g.frac_models_below.map(lambda s: json.loads(s)[str(e)]))
        r = dict(matrix=st, split=sp, unit=u, tol=e, k_empirical_q=kstar(fb, 'fb', np.greater_equal, 0.9), k_empirical=kstar(g, 'test_rmse_mean', np.less_equal, e))
        for nm in ('old', 'fc', 'fcw', 'lfo'):
            if f'q_model_{nm}' in g and g[f'q_model_{nm}'].notna().any():
                r['k_' + nm] = kstar(g, f'q_model_{nm}', np.less_equal, e)
        r['k_model'] = kstar(g, 'pred_rmse', np.less_equal, e)
        if g.pred_rmse_fpe.notna().any(): r['k_model_fpe'] = kstar(g, 'pred_rmse_fpe', np.less_equal, e)
        for nm in ('old', 'fc', 'fcw', 'lfo'):     # mean-RMSE rule: mean RMSE of the (shift-matched) calibration models <= tol, vs the empirical mean-RMSE k
            if f'cal_rmse_mean_{nm}' in g and g[f'cal_rmse_mean_{nm}'].notna().any():
                r['k_mean_' + nm] = kstar(g, f'cal_rmse_mean_{nm}', np.less_equal, e)
        units.append(r)
U = pd.DataFrame(units); er = []
for (st, sp, e), g in U.groupby(['matrix', 'split', 'tol']):
    for nm in ('model', 'model_fpe', 'mean_old', 'mean_fc', 'mean_fcw', 'mean_lfo', 'old', 'fc', 'fcw', 'lfo'):
        if 'k_' + nm not in g or g['k_' + nm].isna().all(): continue
        truth = 'k_empirical' if nm.startswith(('model', 'mean')) else 'k_empirical_q'
        kr, kt = g['k_' + nm].values, g[truth].values
        d = np.log2(kr) - np.log2(kt); m, lo, hi = ci(d)
        er.append(dict(matrix=st, split=sp, tol=e, rule=nm, truth=truth, n_units=len(g), k_rule_median=float(np.median(kr)), k_true_median=float(np.median(kt)),
                       mean_signed_log2_ratio=m, lo=lo, hi=hi, frac_within1=float((np.abs(kr - kt) <= 1).mean()), frac_censored=float(((kr >= KCEN) | (kt >= KCEN)).mean())))
E_ = pd.DataFrame(er); E_.to_csv('results/E6b/stopping.csv', index=False)
pd.set_option('display.width', 220)
print(C.pivot_table(index=['matrix', 'split', 'k'], columns='rule', values='coverage').round(3).to_string())
print(C.pivot_table(index=['matrix', 'split', 'k'], columns='rule', values='halfwidth').round(3).to_string())
print(E_.round(2).to_string())
