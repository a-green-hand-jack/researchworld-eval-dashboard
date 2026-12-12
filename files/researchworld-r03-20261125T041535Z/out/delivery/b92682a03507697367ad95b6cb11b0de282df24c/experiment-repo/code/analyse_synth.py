"""Aggregate synthetic grid: needed k (k*_0.9, right-censored at 32), fitted exponents (Tobit and OLS on log k*, bootstrap over replicates), T5 shallow-optimum check."""
import glob, os, numpy as np, pandas as pd
OUT = os.path.join(os.path.dirname(__file__), '..', 'results')
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f'{OUT}/synth_grid_*.csv'))])
key = ['r', 'coh', 'nu', 'gamma', 'M', 'rep']
assert not df.duplicated(key + ['k', 'selector']).any(); assert df.groupby(key + ['selector']).size().nunique() == 1
df['target'] = df.floor + 0.1 * (1 - df.floor)
def first_k(g, col):
    ok = g[g[col] <= g.target]; return (ok.k.min() if len(ok) else np.nan)
rows = []
for kk, g in df.groupby(key + ['selector']):
    rows.append(dict(zip(key + ['selector'], kk), kstar=first_k(g, 'mse'), kstar_oracle=first_k(g, 'mse_oracle_params'), mse_min=g.mse.min(), k_at_min=g.loc[g.mse.idxmin(), 'k'],
                     mse_maxk=g[g.k == g.k.max()].mse.iloc[0], mse_ridge_min=g.mse_ridge.min() if g.mse_ridge.notna().any() else np.nan,
                     ridge_maxk=g[g.k == g.k.max()].mse_ridge.iloc[0], mu_coh=g.mu_coh.iloc[0]))
K = pd.DataFrame(rows); K['censored'] = K.kstar.isna()
K.to_csv(f'{OUT}/synth_kstar_cells.csv', index=False)
cell = K.groupby(['r', 'coh', 'nu', 'gamma', 'M', 'selector']).agg(kstar_median=('kstar', 'median'), censored_share=('censored', 'mean'), kstar_oracle_median=('kstar_oracle', 'median'), mu_coh=('mu_coh', 'mean'),
    t5_gap_ridge=('ridge_maxk', 'mean')).reset_index(); cell.to_csv(f'{OUT}/synth_kstar_summary.csv', index=False)
# fitted exponents. (a) Tobit: normal log k*, right-censored at log 32 (cells with no k<=32 reaching the target); (b) OLS on uncensored cells (kept for comparison, biased by censoring).
# CI: bootstrap over replicate ids (the unit that re-randomises B, D, targets, history, test rows).
from scipy.optimize import minimize
from scipy.stats import norm
LC = np.log(32.0)
def tobit(X, y, cens, b0):
    def nll(th):
        b, ls = th[:-1], th[-1]; s = np.exp(ls); m = X @ b
        return -(norm.logpdf(y[~cens], m[~cens], s).sum() + norm.logsf((LC - m[cens]) / s).sum())
    th0 = np.append(b0, np.log(np.std(y - X @ b0) + 1e-3)); r = minimize(nll, th0, method='BFGS'); return r.x[:-1]
rng = np.random.default_rng(0); out = []; NREP = int(K.rep.max()) + 1
for sel in ['random', 'greedyA', 'qr']:
    for known in [True, False]:
        d = K[(K.selector == sel) & ((K.M == -1) if known else (K.M > 0))].copy()
        if len(d) < 50: continue
        def design(x): return np.column_stack([np.ones(len(x)), np.log(x.r), np.log(x.nu), x.coh, x.gamma] + ([] if known else [np.log(x.M)]))
        X = design(d); cens = d.censored.values; y = np.where(cens, LC, np.log(d.kstar.fillna(32).values)); reps = d.rep.values
        names = ['intercept', 'log r', 'log nu', 'coh', 'gamma'] + ([] if known else ['log M'])
        b_ols = np.linalg.lstsq(X[~cens], y[~cens], rcond=None)[0]; b_tob = tobit(X, y, cens, b_ols); bo, bt = [], []
        for _ in range(300):
            idx = np.concatenate([np.where(reps == r_)[0] for r_ in rng.integers(0, NREP, NREP)]); c_ = cens[idx]
            o_ = np.linalg.lstsq(X[idx][~c_], y[idx][~c_], rcond=None)[0]; bo.append(o_); bt.append(tobit(X[idx], y[idx], c_, o_))
        bo, bt = np.array(bo), np.array(bt)
        for i, n in enumerate(names):
            for est, beta, bs in [('tobit', b_tob, bt), ('ols_uncensored', b_ols, bo)]:
                out.append(dict(selector=sel, history='known params' if known else 'estimated', estimator=est, term=n, coef=beta[i], lo=np.percentile(bs[:, i], 2.5), hi=np.percentile(bs[:, i], 97.5),
                                n_cells=len(d), censored_share=float(cens.mean())))
pd.DataFrame(out).to_csv(f'{OUT}/synth_exponents.csv', index=False)
# T5: shallow optimum in k for finite M (min over k vs value at k=32), paired over cells
t5 = K[(K.M > 0) & (K.selector == 'greedyA')].copy(); t5['gain_from_stopping'] = t5.mse_maxk - t5.mse_min; t5['ridge_gain'] = t5.ridge_maxk - t5.mse_ridge_min
t5.groupby('M').agg(gain_factor=('gain_from_stopping', 'mean'), ridge_gain=('ridge_gain', 'mean'), k_at_min_median=('k_at_min', 'median')).to_csv(f'{OUT}/synth_t5.csv')
print(pd.read_csv(f'{OUT}/synth_exponents.csv').round(2).to_string()); print(pd.read_csv(f'{OUT}/synth_t5.csv'))
# T5 small-M (run_synth.py t5): interior optimum in k per predictor, paired over replicates (cell = r, M, rep; k in {1..32}).
# gain_stop = E(k=32) - min_k E(k): what stopping early at the best k would save; CI = bootstrap over replicates (20) within (r, M, selector, predictor).
f5 = sorted(glob.glob(f'{OUT}/synth_t5grid_*.csv'))
if f5:
    T5 = pd.concat([pd.read_csv(f) for f in f5]); assert not T5.duplicated(['r', 'M', 'rep', 'k', 'selector']).any()
    rows = []; rng = np.random.default_rng(1)
    for (r, M, sel), g in T5.groupby(['r', 'M', 'selector']):
        for pr in ['factor', 'ridge', 'ols']:
            col = f'mse_{pr}'; pv = g.pivot(index='rep', columns='k', values=col)
            if pr == 'ridge': pv = pv.dropna(axis=1)   # ridge undefined for k > M-5: compare within the k range where it exists
            if pv.shape[1] < 2: continue
            kmax = pv.columns.max(); gain = (pv[kmax] - pv.min(1)).values; kmin = pv.idxmin(1).values
            bs = [gain[rng.integers(0, len(gain), len(gain))].mean() for _ in range(1000)]
            rows.append(dict(r=r, M=M, selector=sel, predictor=pr, k_max_used=kmax, gain_stop=gain.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), k_at_min_median=float(np.median(kmin)),
                             share_interior=float((kmin < kmax).mean()), n_rep=len(gain)))
    pd.DataFrame(rows).to_csv(f'{OUT}/synth_t5_smallM.csv', index=False)
    th = T5[(T5.k < T5.M - 3) & (T5.mse_ols.notna())]; th = th.assign(ratio=th.mse_ols / th.mse_oracle, ratio_theory=th.ols_theory / th.mse_oracle).groupby(['M']).agg(ols_over_oracle=('ratio', 'median'), theory=('ratio_theory', 'median'))
    th.to_csv(f'{OUT}/synth_t5_olstheory.csv'); print(pd.read_csv(f'{OUT}/synth_t5_smallM.csv').round(3).to_string())
