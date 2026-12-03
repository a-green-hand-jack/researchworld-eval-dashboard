"""E9: stopping rules in synthetic family-shift worlds (post-hoc, request idea-review #8 item 2).  python3 -I exp/analyze_e9.py -> results/E9/{kstar_units,summary,gap}.csv
Input: results/E9/e9_*.parquet (exp/e9_shift_synth.py).  Unit = (kind, h, nf, s, rep, fold); s = loading-offset size (0 = no-shift control).
Rules (MSE forecast at each k compared with the tolerance, k = smallest grid k meeting it, KCEN = 60 if never):  naive; d3; H6 mean = rho_mean^2 x d3 and H6 q90 = rho_q90^2 x d3 (rho: RMS-scale
multiplier from the inner leave-family-group-out folds, pre-declared choices of exp/h6_shift.py: mean for gaps, 0.9-quantile for stopping), H6 per-k mean (variant);  conformal = the mean MSE of the 25% random calibration models (same fold,
fit on the other 75%).  Truth: smallest k whose measured test MSE (held-out families) meets the tolerance.  Tolerances: abs tau in {0.6,0.7,0.8} on sqrt(MSE/mean-predictor MSE);
rel delta in {0.2,0.4,0.8}: MSE <= (1+delta)^2 x floor (truth: true floor of the test families; rules: the fit's own psi on the targets).
Per cell: log2(k_rule/k_true) over units where both reach the tolerance ('uncens') and over all (censored at KCEN); premature-stop (miss) rate (rule stops where measured MSE is above the tolerance);
fraction of units where the rule never stops; interval [k*(d3), k*(H6 q90 | mean)] coverage of the measured k*.  gap.csv: median forecast/measured - 1 per k-pooled cell and rule, and the fraction of (unit, k) where the forecast is below
the measured MSE (optimistic)."""
import glob
import numpy as np, pandas as pd
KCEN, B = 60, 2000
TAUS, DELTAS = (0.6, 0.7, 0.8), (0.2, 0.4, 0.8)
rng = np.random.default_rng(0)
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/E9/e9_*.parquet'))], ignore_index=True)
unit = ['kind', 'h', 'nf', 's', 'rep', 'fold']
D['M'] = D.M.astype(int)
F = {'naive': lambda g: g.naive.values, 'd3': lambda g: g.d3.values, 'h6mean': lambda g: g.rho_mean.values ** 2 * g.d3.values, 'h6q90': lambda g: g.rho_q90.values ** 2 * g.d3.values,
     'h6pk': lambda g: g.rho_k_mean.values ** 2 * g.d3.values, 'conformal': lambda g: g.cal_mse.values}
rows = []
for key, g in D.groupby(unit):
    g = g.sort_values('k'); ks = g.k.values
    def kst(ok):
        w = np.where(ok)[0]; return int(ks[w[0]]) if len(w) else KCEN
    specs = [('abs', t, t ** 2 * g.mean_pred.values, t ** 2 * g.mean_pred.values) for t in TAUS] + [('rel', d, (1 + d) ** 2 * g.floor_mse.values, (1 + d) ** 2 * g.floor_hat.values) for d in DELTAS]
    for tt, tol, thr_true, thr_rule in specs:
        r = dict(zip(unit, key)); r['M'] = int(g.M.iloc[0]); r['tol_type'] = tt; r['tol'] = tol; r['k_true'] = kst(g.measured.values <= thr_true)
        for f, fn in F.items():
            k = kst(fn(g) <= thr_rule); r['k_' + f] = k
            r['early_' + f] = float(g.measured.values[ks == k][0] > thr_true[ks == k][0]) if k < KCEN else np.nan
        rows.append(r)
U = pd.DataFrame(rows); U.to_csv('results/E9/kstar_units.csv', index=False)


def boot(x):
    x = np.asarray(x, float)
    if len(x) < 2: return (float(x.mean()) if len(x) else np.nan), np.nan, np.nan
    b = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return float(x.mean()), *np.percentile(b, [2.5, 97.5])


def summ(g, label):
    out = []; kt = g.k_true.values
    for f in F:
        kr = g['k_' + f].values; d = np.log2(kr) - np.log2(kt); both = (kr < KCEN) & (kt < KCEN)
        r = dict(label, rule=f, n_units=len(g), frac_true_censored=float((kt >= KCEN).mean()), frac_rule_never=float((kr >= KCEN).mean()), n_uncens=int(both.sum()),
                 miss_rate=float(np.nanmean(g['early_' + f])) if (kr < KCEN).any() else np.nan, n_stopped=int((kr < KCEN).sum()),
                 kstar_true_median=float(np.median(kt)), kstar_rule_median=float(np.median(kr)))
        m, lo, hi = boot(d); r.update(log2_ratio_all=m, all_lo=lo, all_hi=hi)
        if both.sum() >= 2:
            m, lo, hi = boot(d[both]); r.update(log2_ratio_uncens=m, uncens_lo=lo, uncens_hi=hi)
        if f in ('h6mean', 'h6q90', 'h6pk'):
            k0 = g.k_d3.values; cov = (k0 <= kt) & (kt <= kr); u = (kt < KCEN) & (kr < KCEN)
            r.update(interval_cover=float(cov.mean()), interval_cover_uncens=float(cov[u].mean()) if u.sum() else np.nan, interval_below=float((kt < k0).mean()), interval_above=float((kt > kr).mean()))
        out.append(r)
    return out


S = []
for (tt, tol), g in U.groupby(['tol_type', 'tol']):
    for s, gg in g.groupby('s'): S += summ(gg, dict(tol_type=tt, tol=tol, s=s, by='all', val='all'))
    for by in ('M', 'h', 'kind'):
        for (s, v), gg in g.groupby(['s', by]): S += summ(gg, dict(tol_type=tt, tol=tol, s=s, by=by, val=v))
S = pd.DataFrame(S); S.to_csv('results/E9/summary.csv', index=False)
# gap of the forecasts at each k (RMS scale) per shift size
G = []
for (s, M), g in D.groupby(['s', 'M']):
    for f, fn in F.items():
        gap = np.sqrt(fn(g) / g.measured.values) - 1
        G.append(dict(s=s, M=M, rule=f, median_gap=float(np.median(gap)), mean_abs_gap=float(np.abs(gap).mean()), frac_optimistic=float((gap < 0).mean()), frac_gap10=float((np.abs(gap) <= 0.1).mean()), n=len(g)))
pd.DataFrame(G).to_csv('results/E9/gap.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 600)
print(pd.DataFrame(G).pivot_table(index=['s', 'M'], columns='rule', values='median_gap').round(3).to_string())
print(pd.DataFrame(G).pivot_table(index=['s'], columns='rule', values='frac_optimistic').round(3).to_string())
c = ['tol_type', 'tol', 's', 'rule', 'n_units', 'frac_true_censored', 'frac_rule_never', 'n_uncens', 'log2_ratio_uncens', 'uncens_lo', 'uncens_hi', 'miss_rate', 'interval_cover']
print(S[(S.by == 'all') & (S.tol_type == 'abs') & (S.tol == 0.7)][c].round(3).to_string())
