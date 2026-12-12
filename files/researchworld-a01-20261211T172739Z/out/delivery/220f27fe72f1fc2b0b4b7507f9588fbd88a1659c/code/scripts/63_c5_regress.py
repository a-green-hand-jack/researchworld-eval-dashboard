"""C5 analysis: (i) per pseudo-board cost ratio rule/mean with a 95% bootstrap CI over its targets and verdict (margin [0.8,1.25]);
(ii) cluster-robust (cluster = pseudo-board) OLS of log(cost ratio) on log m, mean pairwise correlation, het, headroom of target, log initial rank, standardised gap, per rule and unit; target = log_ratio, rows = (pseudo-board, target);
(iii) fitted-sim vs board comparison.   python3 code/scripts/63_c5_regress.py OUTDIR PSEUDO.parquet [...] -- FITTED.csv [...]"""
import sys, os, json, numpy as np, pandas as pd, statsmodels.formula.api as smf
a = sys.argv[1:]; out = a[0]; i = a.index('--') if '--' in a else len(a); pf = a[1:i]; ff = a[i + 1:]; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(3)
D = pd.concat([pd.read_parquet(f) for f in pf], ignore_index=True); LO, HI = np.log(0.8), np.log(1.25)
def verdict(lo, hi): return 'lower' if hi < LO else 'higher' if lo > HI else 'equivalent' if (lo >= LO and hi <= HI) else 'undecided'
rows = []
for (b, p, kind, u, r), g in D.groupby(['board', 'pseudo', 'kind', 'unit', 'rule']):
    x = g.log_ratio.values; bs = np.median(x[rng.integers(0, len(x), (300, len(x)))], axis=1); lo, hi = np.quantile(bs, [.025, .975]); f = g.iloc[0]
    rows.append(dict(board=b, pseudo=p, kind=kind, unit=u, rule=r, m=f.m, n=f.n, corr=f['corr'], het=f.het, headroom_top10=f.headroom_top10, n_targets=len(x), ratio=float(np.exp(np.median(x))), lo=float(np.exp(lo)), hi=float(np.exp(hi)), verdict=verdict(lo, hi), resampled='targets within the pseudo-board (B=300)'))
P = pd.DataFrame(rows); P.to_csv(f'{out}/pseudo_ratios.csv', index=False)
co = []
for (b, u, r), g in D.groupby(['board', 'unit', 'rule']):
    g = g.assign(logm=np.log(g.m), logrank=g.log_rank, gz=(g.gap_z - g.gap_z.mean()) / g.gap_z.std()); fm = 'log_ratio ~ corr + het + logrank + gz + headroom_t' + (' + logm' if g.m.nunique() > 1 else '')
    if g.pseudo.nunique() < 20: continue
    if g['corr'].std() < 1e-6: continue
    try:
        res = smf.ols(fm, data=g).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g.pseudo)[0]})
    except Exception as e: print('fail', b, u, r, e); continue
    ci = res.conf_int()
    for k in res.params.index:
        sx = 0.0 if k == 'Intercept' else float(g[k].std())          # coefficient per one standard deviation of the regressor in the fitted rows (comparable across terms)
        co.append(dict(board=b, unit=u, rule=r, term=k, coef=res.params[k], lo=ci.loc[k, 0], hi=ci.loc[k, 1], sd_x=sx, coef_per_sd=res.params[k] * sx, lo_per_sd=ci.loc[k, 0] * sx, hi_per_sd=ci.loc[k, 1] * sx, p=res.pvalues[k], n_rows=int(res.nobs), n_clusters=g.pseudo.nunique(), cluster='pseudo-board', formula=fm))
pd.DataFrame(co).to_csv(f'{out}/c5_regression.csv', index=False)
if ff:
    F = pd.concat([pd.read_csv(f) for f in ff]); cmp = []
    F['targets'] = F['targets'].fillna('top40') if 'targets' in F else 'top40'
    for (tt, b, u, r), g in F.groupby(['targets', 'board', 'unit', 'rule']):
        bd = g[g.source == 'board'].median_ratio.iloc[0]
        for mod, gm in g[g.source == 'sim'].groupby('model'):
            lm = np.log(gm.median_ratio.values); lo, hi = np.quantile(lm, [.025, .975]); vs = verdict(lo, hi); vb = verdict(np.log(bd), np.log(bd))
            cmp.append(dict(target_set=tt, board=b, unit=u, rule=r, sim_model=mod, board_ratio=bd, sim_median=float(np.exp(np.median(lm))), sim_lo=float(np.exp(lo)), sim_hi=float(np.exp(hi)), seeds=len(lm), verdict_sim=vs, verdict_board_point=vb, same_verdict=vs == vb,
                            log_diff=float(np.median(lm) - np.log(bd)), within_tol=bool(abs(np.median(lm) - np.log(bd)) <= np.log(1.25)), targets={'top40': 'initial rank 2-41 under the board rule', 'strat': 'stratified 540-target set (weighted median)'}[tt]))
    pd.DataFrame(cmp).to_csv(f'{out}/fitted_sim_vs_board.csv', index=False)
print('done')
