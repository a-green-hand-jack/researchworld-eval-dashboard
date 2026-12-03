"""H6 inside the k* rule on the family-held-out folds of E6 (post-hoc, request idea-review #8 item 1).  python3 -I exp/analyze_e6h6.py
Input: results/E6d3/<S>/e6_*.parquet (d3_rmse, test_rmse_mean per split/k) and results/E6h6/<S>/e6h6_*.parquet (exp/e6_h6.py: rho_j(k) from the inner leave-family-out folds).
Per unit (rep, family fold) and tol in {0.5,0.6,0.7}: rho_hat variants (pre-declared in exp/h6_shift.py: mean over inner folds and k for gaps, 0.9-quantile for stopping):
  q90 / mean : rho_rms = sqrt(mean mse)/d3 forecast (RMS scale, as H6);  q90m / meanm : rho_mean = mean per-model RMSE / d3 forecast (the statistic of the E6 truth);  pk : per-k mean over inner folds.
Rules (k = smallest grid k with forecast <= tol, KCEN=60 if never): d3 (E6d3 forecast), H6-variant = rho_hat(k) x d3 forecast.  Truth = smallest k with the test block's mean RMSE <= tol.
Interval [k*(d3), k*(H6)]: covers the measured k* when k*(d3) <= k_true <= k*(H6) (censored values at KCEN count as reached at KCEN);
also 'covered_uncens' (units where truth and both ends are below KCEN).  Same summaries as exp/analyze_e6d3.py (log2 ratio all / uncensored, frac_stop_early, 95% bootstrap CI).
-> results/E6h6/{kstar_units,summary}.csv ; rho_summary.csv (rho_hat per unit)"""
import glob
import numpy as np, pandas as pd
KCEN, EPS, B = 60, (0.5, 0.6, 0.7), 4000
rng = np.random.default_rng(1)
E = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for f in sorted(glob.glob('results/E6d3/A[12]/e6_*_rep*.parquet'))], ignore_index=True)
E = E[(E.split == 'family') & (E.selector == 'greedyA') & (E.method == 'fa')]
R = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/E6h6/A[12]/e6h6_*.parquet'))], ignore_index=True)
R = R.replace([np.inf, -np.inf], np.nan).dropna(subset=['rho_rms', 'rho_mean'])


def kst(ks, v, thr):
    ok = np.where(v <= thr)[0]
    return int(ks[ok[0]]) if len(ok) else KCEN


def boot(x):
    x = np.asarray(x, float)
    if len(x) < 2: return (float(x.mean()) if len(x) else np.nan), np.nan, np.nan
    b = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return float(x.mean()), *np.percentile(b, [2.5, 97.5])


rows, rhos = [], []
for (st, rep, fold), g in E.groupby(['setting', 'rep', 'fold']):
    g = g.sort_values('k'); ks = g.k.values; d3 = g.d3_rmse.values; tm = g.test_rmse_mean.values
    r = R[(R.setting == st) & (R.rep == rep) & (R.fold == fold)]
    if len(r) == 0: continue
    var = {'mean': np.full(len(ks), r.rho_rms.mean()), 'q90': np.full(len(ks), r.rho_rms.quantile(0.9)),
           'meanm': np.full(len(ks), r.rho_mean.mean()), 'q90m': np.full(len(ks), r.rho_mean.quantile(0.9))}
    pk = r.groupby('k').rho_rms.mean(); var['pk'] = np.array([pk.get(k, np.nan) for k in ks]); var['pk'] = np.where(np.isnan(var['pk']), np.nanmean(var['pk']), var['pk'])
    rhos.append(dict(matrix=st, rep=rep, fold=fold, r=int(r.r.iloc[0]), n_inner=int(r.inner.nunique()), rho_mean=float(r.rho_rms.mean()), rho_q90=float(r.rho_rms.quantile(0.9)),
                     rhom_mean=float(r.rho_mean.mean()), rhom_q90=float(r.rho_mean.quantile(0.9))))
    for e in EPS:
        row = dict(matrix=st, rep=rep, fold=fold, tol=e, k_true=kst(ks, tm, e), k_d3=kst(ks, d3, e))
        for v, rho in var.items():
            row['k_' + v] = kst(ks, rho * d3, e)
        for v in ['d3'] + list(var):
            k = row['k_' + v]; row['early_' + v] = float(tm[ks == k][0] > e) if k < KCEN else np.nan
        rows.append(row)
U = pd.DataFrame(rows); U.to_csv('results/E6h6/kstar_units.csv', index=False); pd.DataFrame(rhos).to_csv('results/E6h6/rho_summary.csv', index=False)
out = []
for (st, e), g in U.groupby(['matrix', 'tol']):
    kt = g.k_true.values; lo_ = np.log2(g.k_d3.values)
    for v in ['d3'] + ['mean', 'q90', 'meanm', 'q90m', 'pk']:
        kr = g['k_' + v].values; d = np.log2(kr) - np.log2(kt); both = (kr < KCEN) & (kt < KCEN)
        row = dict(matrix=st, tol=e, rule=v, n_units=len(g), kstar_rule_median=float(np.median(kr)), kstar_true_median=float(np.median(kt)), frac_rule_censored=float((kr >= KCEN).mean()),
                   frac_true_censored=float((kt >= KCEN).mean()), n_uncens=int(both.sum()), frac_stop_early=float(np.nanmean(g['early_' + v])) if (kr < KCEN).any() else np.nan)
        m, lo, hi = boot(d); row.update(log2_ratio_all=m, all_lo=lo, all_hi=hi, mean_abs_log2_all=float(np.abs(d).mean()))
        if both.sum() >= 2:
            m, lo, hi = boot(d[both]); row.update(log2_ratio_uncens=m, uncens_lo=lo, uncens_hi=hi)
        if v != 'd3':
            k0 = g.k_d3.values; cov = (k0 <= kt) & (kt <= kr); u = (kt < KCEN) & (kr < KCEN) & (k0 < KCEN)
            row.update(interval_cover=float(cov.mean()), interval_cover_uncens=float(cov[u].mean()) if u.sum() else np.nan, n_interval_uncens=int(u.sum()),
                       interval_below=float((kt < k0).mean()), interval_above=float((kt > kr).mean()))
            m, lo, hi = boot(np.abs(d) - np.abs(np.log2(g.k_d3.values) - np.log2(kt))); row.update(absdiff_vs_d3=m, absdiff_lo=lo, absdiff_hi=hi)
        out.append(row)
S = pd.DataFrame(out); S.to_csv('results/E6h6/summary.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
print(pd.DataFrame(rhos).groupby('matrix')[['rho_mean', 'rho_q90', 'rhom_mean', 'rhom_q90']].describe().round(2).T.to_string())
print(S[['matrix', 'tol', 'rule', 'n_units', 'kstar_rule_median', 'kstar_true_median', 'log2_ratio_all', 'all_lo', 'all_hi', 'frac_rule_censored', 'frac_true_censored',
         'log2_ratio_uncens', 'n_uncens', 'frac_stop_early', 'interval_cover', 'interval_cover_uncens', 'n_interval_uncens', 'absdiff_vs_d3']].round(2).to_string())
