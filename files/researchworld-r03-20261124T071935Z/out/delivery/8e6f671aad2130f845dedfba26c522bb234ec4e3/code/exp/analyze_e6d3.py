"""k* with the d3 forecast (post-hoc, request idea-review #8).  python3 -I exp/analyze_e6d3.py -> results/E6d3/{kstar_units,stopping_error}.csv
Input: results/E6d3/<S>/e6_*_rep*.parquet (exp/e6_shift.py with the extra column d3_rmse; pred_rmse reproduces results/E6 exactly).
Units = (rep, fold) of a split; selector greedyA + FA.  Rules (k = smallest grid k meeting the condition; KCEN = never reached):
  model   : first-version rule of exp/analyze_e6.py, predicted RMSE of the fitted model (naive plug-in) <= eps
  d3      : the same predicted RMSE x sqrt(exp((a+b q_k)/(M-e))), a=5.3 b=3.2 e=-1.7 fixed, M = proper-train models
  conformal: mean leave-out RMSE of the calibration models <= eps (unchanged)
Truth: smallest grid k with the test block's mean RMSE <= eps.  Two summaries of log2(k_rule/k_true): 'all' = every unit with censored values at KCEN
(as figdata/kstar.csv), 'uncens' = units where both the rule and the truth reached eps.  Also: frac_stop_early = rule stops at a k where the measured
test RMSE is above eps (premature stop); paired difference of |log2 ratio| (d3 - model) with a bootstrap over units (negative = d3 closer to the truth)."""
import glob
import numpy as np, pandas as pd
KCEN = 60
EPS = (0.5, 0.6, 0.7)
B = 4000
rng = np.random.default_rng(0)
D = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for f in sorted(glob.glob('results/E6d3/*/e6_*_rep*.parquet'))], ignore_index=True)
D = D[(D.selector == 'greedyA') & (D.method == 'fa')]
D['unit'] = D.rep.astype(str) + '_' + D.split + '_' + D.fold.astype(str)


def kstar(g, col, thr):
    ok = g[g[col].values <= thr]
    return int(ok.k.iloc[0]) if len(ok) else KCEN


def boot(x):
    x = np.asarray(x, float); idx = rng.integers(0, len(x), (B, len(x))); b = x[idx].mean(1)
    return x.mean(), *np.percentile(b, [2.5, 97.5])


units = []
for (st, sp, u), g in D.groupby(['setting', 'split', 'unit']):
    g = g.sort_values('k').reset_index(drop=True)
    for e in EPS:
        r = dict(matrix=st, split=sp, unit=u, tol=e, k_true=kstar(g, 'test_rmse_mean', e))
        for rule, col in (('model', 'pred_rmse'), ('d3', 'd3_rmse'), ('conformal', 'cal_rmse_mean')):
            k = kstar(g, col, e); r['k_' + rule] = k
            r['early_' + rule] = float(g.loc[g.k == k, 'test_rmse_mean'].iloc[0] > e) if k < KCEN else np.nan
        units.append(r)
U = pd.DataFrame(units); U.to_csv('results/E6d3/kstar_units.csv', index=False)
rows = []
for (st, sp, e), g in U.groupby(['matrix', 'split', 'tol']):
    kt = g.k_true.values; err = {}
    for rule in ('model', 'd3', 'conformal'):
        kr = g['k_' + rule].values; d = np.log2(kr) - np.log2(kt); err[rule] = d
        both = (kr < KCEN) & (kt < KCEN)
        row = dict(matrix=st, split=sp, tol=e, rule=rule, n_units=len(g), kstar_rule_median=float(np.median(kr)), kstar_true_median=float(np.median(kt)),
                   frac_rule_censored=float((kr >= KCEN).mean()), frac_true_censored=float((kt >= KCEN).mean()), frac_either_censored=float((~both).mean()),
                   frac_stop_early=float(np.nanmean(g['early_' + rule])) if (kr < KCEN).any() else np.nan, n_uncens=int(both.sum()))
        m, lo, hi = boot(d); row.update(log2_ratio_all=m, all_lo=lo, all_hi=hi, mean_abs_log2_all=float(np.abs(d).mean()))
        if both.sum() >= 2:
            m, lo, hi = boot(d[both]); row.update(log2_ratio_uncens=m, uncens_lo=lo, uncens_hi=hi)
        rows.append(row)
    for rule in ('d3', 'conformal'):
        pd_ = np.abs(err[rule]) - np.abs(err['model']); m, lo, hi = boot(pd_)
        for r_ in rows[-3:]:
            if r_['rule'] == rule: r_.update(abs_diff_vs_model=m, abs_diff_lo=lo, abs_diff_hi=hi)
E = pd.DataFrame(rows); E.to_csv('results/E6d3/stopping_error.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
print(E[E.split == 'family'][['matrix', 'tol', 'rule', 'n_units', 'kstar_rule_median', 'kstar_true_median', 'log2_ratio_all', 'all_lo', 'all_hi', 'frac_rule_censored', 'frac_true_censored',
                              'log2_ratio_uncens', 'n_uncens', 'frac_stop_early', 'abs_diff_vs_model', 'abs_diff_lo', 'abs_diff_hi']].round(2).to_string())
