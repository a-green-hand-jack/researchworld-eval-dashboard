"""k* on the synthetic grids with the k grid extended to 40 and with floor-relative tolerances (post-hoc, request idea-review #8 item 3).  python3 -I exp/analyze_kstar_ext.py
Input: results/E1d3x/d3_*.parquet (exp/e1_d3.py with E1D3_KS=1,2,3,5,8,12,20,30,40; same seed 4242 and cells as results/E1d3, k <= N-3; columns floor_mse = true noise variance of the targets,
floor_hat = the fit's own psi on the targets).  Unit = (grid, kind, N, h, M, rep, plug); data are drawn from the fitted family (zero shift: the test sample is a fresh draw of the same world).
Tolerances: (a) absolute tau in {0.5,0.6,0.7}: sqrt(MSE / mean-predictor MSE) <= tau, as results/E1d3/kstar_*.csv; at h = 0.3 the noise floor sqrt(floor_mse/mean_pred) ~ 0.84 lies above every tau, so
the truth is censored at any k (reported: floor ratio per h);  (b) floor-relative delta in {0.1,0.2,0.4}: RMSE <= (1+delta) x floor RMSE; truth: measured MSE <= (1+delta)^2 floor_mse (true floor);
rule: forecast MSE <= (1+delta)^2 floor_hat (the fit's own floor, available to the user).  Rules: oracle (true parameters; floor_mse), naive, fm, d3.  KCEN = 60 (never).
Summaries as analyze_kstar_synth.py (log2(k_rule/k_true) all/uncensored; censoring; paired |log2| change of d3 vs fm), and the premature-stop (miss) rate: the rule stops at a k where the measured
MSE of the same fit is above the tolerance -> results/E1d3x/{kstar_ext_units,kstar_ext_summary,floor_ratio}.csv"""
import glob
import numpy as np, pandas as pd
KCEN, B = 60, 4000
TAUS, DELTAS = (0.5, 0.6, 0.7), (0.1, 0.2, 0.4)
FC = ['oracle', 'naive', 'fm', 'd3']
rng = np.random.default_rng(0)
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/E1d3x/d3_*.parquet'))], ignore_index=True)
D = D[D.plug == 'cv']
unit = ['grid', 'kind', 'N', 'h', 'M', 'rep']
fr = D.groupby(['grid', 'kind', 'N', 'h', 'k']).apply(lambda g: pd.Series(dict(floor_ratio=float(np.sqrt(g.floor_mse.mean() / g.mean_pred.mean())),
                                                                              best_measured_ratio=float(np.sqrt(g.measured.mean() / g.mean_pred.mean()))))).reset_index()
fr[fr.k.isin([20, 40])].to_csv('results/E1d3x/floor_ratio.csv', index=False)
rows = []
for key, g in D.groupby(unit):
    g = g.sort_values('k'); ks = g.k.values
    def kst(ok):
        w = np.where(ok)[0]; return int(ks[w[0]]) if len(w) else KCEN
    specs = [('abs', t, (t ** 2) * g.mean_pred.values, (t ** 2) * g.mean_pred.values) for t in TAUS]
    specs += [('rel', d, (1 + d) ** 2 * g.floor_mse.values, (1 + d) ** 2 * g.floor_hat.values) for d in DELTAS]
    for kind_, tol, thr_true, thr_rule in specs:
        r = dict(zip(unit, key)); r['tol_type'] = kind_; r['tol'] = tol; r['k_true'] = kst(g.measured.values <= thr_true)
        for f in FC:
            thr = thr_true if f == 'oracle' else thr_rule
            k = kst(g[f].values <= thr); r['k_' + f] = k
            r['early_' + f] = float(g.measured.values[ks == k][0] > thr_true[ks == k][0]) if k < KCEN else np.nan
        rows.append(r)
U = pd.DataFrame(rows); U.to_csv('results/E1d3x/kstar_ext_units.csv', index=False)


def boot(x):
    x = np.asarray(x, float)
    if len(x) < 2: return (float(x.mean()) if len(x) else np.nan), np.nan, np.nan
    b = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return float(x.mean()), *np.percentile(b, [2.5, 97.5])


def summ(g, label):
    out = []; kt = g.k_true.values; err = {}
    for f in FC:
        kr = g['k_' + f].values; d = np.log2(kr) - np.log2(kt); err[f] = d; both = (kr < KCEN) & (kt < KCEN)
        r = dict(label, rule=f, n_units=len(g), frac_true_censored=float((kt >= KCEN).mean()), frac_rule_censored=float((kr >= KCEN).mean()), n_uncens=int(both.sum()),
                 kstar_true_median=float(np.median(kt)), kstar_rule_median=float(np.median(kr)),
                 miss_rate=float(np.nanmean(g['early_' + f])) if (kr < KCEN).any() else np.nan, n_stopped=int((kr < KCEN).sum()))
        m, lo, hi = boot(d); r.update(log2_ratio_all=m, all_lo=lo, all_hi=hi)
        if both.sum() >= 2:
            m, lo, hi = boot(d[both]); r.update(log2_ratio_uncens=m, uncens_lo=lo, uncens_hi=hi)
        out.append(r)
    both = (g.k_d3.values < KCEN) & (g.k_fm.values < KCEN) & (g.k_true.values < KCEN)
    if both.sum() >= 2:
        m, lo, hi = boot((np.abs(err['d3']) - np.abs(err['fm']))[both])
        for r in out:
            if r['rule'] == 'd3': r.update(absdiff_vs_fm_uncens=m, absdiff_lo=lo, absdiff_hi=hi)
    return out


S = []
for (tt, tol), g in U.groupby(['tol_type', 'tol']):
    S += summ(g, dict(tol_type=tt, tol=tol, by='all', val='all'))
    for by in ('h', 'M', 'kind'):
        for v, gg in g.groupby(by): S += summ(gg, dict(tol_type=tt, tol=tol, by=by, val=v))
S = pd.DataFrame(S); S.to_csv('results/E1d3x/kstar_ext_summary.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
c = ['tol_type', 'tol', 'val', 'rule', 'n_units', 'frac_true_censored', 'frac_rule_censored', 'n_uncens', 'log2_ratio_uncens', 'uncens_lo', 'uncens_hi', 'miss_rate', 'kstar_true_median', 'kstar_rule_median']
print(S[(S.by == 'all')][c].round(3).to_string()); print(S[(S.by == 'h') & (S.tol_type == 'abs')][c].round(3).to_string())
print(fr[fr.k == 40].groupby('h')[['floor_ratio', 'best_measured_ratio']].median().round(3))
