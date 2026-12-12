"""Aggregate E3 (WSC null), E4 (shift), E5 (CV+), E7 (CIFAR-10H), E8 (Prop 2 check). Usage: python analyze_misc.py <results_dir> <outdir>"""
import sys, os, json
import numpy as np, pandas as pd
from scipy import stats
rd, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(max(n, 2)); h = stats.t.ppf(0.975, max(n - 1, 1)) * se
    return m, se, m - h, m + h
res = {}
# ---------------- E3
if os.path.exists(f'{rd}/e3_wsc.csv'):
    d = pd.read_csv(f'{rd}/e3_wsc.csv')
    t = d.groupby(['p', 'n_test'])['wsc'].agg(['mean', 'std', 'count']).reset_index()
    t['deficit'] = 0.9 - t['mean']; t['se'] = t['std'] / np.sqrt(t['count'])
    t.to_csv(f'{out}/e3_table.csv', index=False)
    res['E3'] = {f'p{p}_n{n}': dict(mean=float(m), se=float(s), deficit=float(0.9 - m)) for p, n, m, s in zip(t.p, t.n_test, t['mean'], t.se)}
# ---------------- E4
if os.path.exists(f'{rd}/e4_shift.csv'):
    d = pd.read_csv(f'{rd}/e4_shift.csv')
    rows = []
    for k, g in d.groupby(['noise', 'het', 'tau', 'method', 'scheme']):
        m, se, lo, hi = tci(g['cov']); rows.append(dict(zip(['noise', 'het', 'tau', 'method', 'scheme'], k), cov=m, se=se, lo=lo, hi=hi,
                                                         cov_hi=g.cov_x1_hi.mean(), cov_lo=g.cov_x1_lo.mean(), ess=g.ess.mean(), n=len(g)))
    t = pd.DataFrame(rows); t.to_csv(f'{out}/e4_table.csv', index=False)
    h6 = {}
    s3 = t[(t.tau == 3.0) & (t.het == 1) & (t.method == 'euc')]
    h6['het1_tau3_euc_unweighted_deficit'] = {r.noise: float(0.9 - r.cov) for r in s3[s3.scheme == 'unweighted'].itertuples()}
    h6['het1_tau3_euc_weighted_cov_minus_target_in_se'] = {r.noise: float((r.cov - 0.9) / r.se) for r in s3[s3.scheme == 'weighted'].itertuples()}
    h0 = t[(t.het == 0) & (t.scheme == 'unweighted')]
    h6['het0_max_abs_deficit'] = float((h0['cov'] - 0.9).abs().max())
    h6['het0_n_exceed_001'] = int(((h0['cov'] - 0.9).abs() > 0.01).sum()); h6['het0_n_total'] = int(len(h0))
    h6['het0_mean_deficit_tau3'] = {m: float((0.9 - h0[(h0.method == m) & (h0.tau == 3.0)]['cov']).mean()) for m in ('euc', 'ait', 'euc-n', 'ait-n')}
    h6['ess_by_tau'] = {str(k): float(v) for k, v in t.groupby('tau').ess.mean().items()}
    h6['het1_tau3_cov_high_x1'] = {m: float(t[(t.het == 1) & (t.tau == 3.0) & (t.method == m) & (t.scheme == 'unweighted')]['cov_hi'].mean()) for m in ('euc', 'ait', 'euc-n', 'ait-n')}
    for m in ('euc', 'ait', 'euc-n', 'ait-n'):
        x = t[(t.het == 1) & (t.tau == 3.0) & (t.method == m) & (t.scheme == 'unweighted')]
        y = t[(t.het == 1) & (t.tau == 3.0) & (t.method == m) & (t.scheme == 'weighted')]
        h6[f'het1_tau3_{m}_unweighted_deficit_mean'] = float((0.9 - x['cov']).mean()); h6[f'het1_tau3_{m}_weighted_deficit_mean'] = float((0.9 - y['cov']).mean())
    res['E4'] = h6
# ---------------- E5
if os.path.exists(f'{rd}/e5_cvplus.csv'):
    d = pd.read_csv(f'{rd}/e5_cvplus.csv')
    rows = []
    for (noise, nt, sc), g in d.groupby(['noise', 'ntot', 'score']):
        a = g[g.scheme == 'split'].set_index('rep'); b = g[g.scheme == 'cv+'].set_index('rep')
        dm = (b.log10mass - a.log10mass).dropna()
        m, se, lo, hi = tci(dm)
        rows.append(dict(noise=noise, ntot=nt, score=sc, cov_split=a['cov'].mean(), cov_cv=b['cov'].mean(), sd_split=a['cov'].std(), sd_cv=b['cov'].std(),
                         q05_split=a['cov'].quantile(.05), q05_cv=b['cov'].quantile(.05), mass_split=a.log10mass.mean(), mass_cv=b.log10mass.mean(),
                         dmass=m, dmass_lo=lo, dmass_hi=hi, n=len(dm)))
    t = pd.DataFrame(rows); t.to_csv(f'{out}/e5_table.csv', index=False)
    t['ok'] = (t.dmass_hi < 0) & (t.sd_cv < t.sd_split)
    res['E5'] = {f'{sc}': int(g.ok.sum()) for sc, g in t.groupby('score')}; res['E5_cells'] = int(len(t) // 2)
# ---------------- E7
if os.path.exists(f'{rd}/e7_real.csv'):
    d = pd.read_csv(f'{rd}/e7_real.csv')
    gcols = [f'cov_cf_{i}' for i in range(3)]; ecols = [f'cov_ent_{i}' for i in range(3)]
    d['gap_cf'] = d[gcols].max(1) - d[gcols].min(1); d['gap_ent'] = d[ecols].max(1) - d[ecols].min(1); d['wsc_def'] = d.wsc - d.wsc_null
    d['class_gap'] = d.cov_class_max - d.cov_class_min
    rows = []
    for (al, m), g in d.groupby(['alpha', 'method']):
        r = dict(alpha=al, method=m, splits=len(g))
        for c in ['cov', 'wsc_def', 'gap_cf', 'gap_ent', 'log10mass', 'cov_class_min', 'class_gap', 'floor_frac', 'inf_frac', 'thr_med']:
            r[c] = g[c].mean(); r[c + '_sd'] = g[c].std()
        for c in gcols + ecols: r[c] = g[c].mean()
        rows.append(r)
    t = pd.DataFrame(rows); t.to_csv(f'{out}/e7_table.csv', index=False)
    p = d[d.alpha == 0.1]; n_cal = 1000; k = int(np.ceil((n_cal + 1) * 0.9)); l = n_cal + 1 - k
    sd_beta = float(np.sqrt(k * l / ((n_cal + 1) ** 2 * (n_cal + 2))))
    se = p.groupby('method')['cov'].agg(['mean', 'std', 'count'])
    se['se'] = se['std'] / np.sqrt(se['count'])
    se['ok'] = (se['mean'] >= 0.9 - 3 * se.se) & (se['mean'] <= 0.9 + 1 / (n_cal + 1) + 3 * se.se)
    res['E7'] = dict(beta_sd_cal1000=sd_beta, mean_cov_ok=int(se.ok.sum()), methods=int(len(se)), cov_range=[float(se['mean'].min()), float(se['mean'].max())],
                     sd_cov_range=[float(se['std'].min()), float(se['std'].max())], not_ok=list(se.index[~se.ok]))
# ---------------- E8
if os.path.exists(f'{rd}/e8_prop2.csv'):
    d = pd.read_csv(f'{rd}/e8_prop2.csv'); d.to_csv(f'{out}/e8_table.csv', index=False)
    res['E8'] = {'jacobian_max_err': float(d[d.part == 'jacobian'].value.max()),
                 'leb_ait_ball_median_rel_err_max': float(d[d.part == 'leb_ait_ball'].value.max()),
                 'leb_ait_ball_median_rel_err_median': float(d[d.part == 'leb_ait_ball'].value.median())}
json.dump(res, open(f'{out}/misc_results.json', 'w'), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
