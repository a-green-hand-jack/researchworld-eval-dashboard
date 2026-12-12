"""H6: does the history-fitted model flag idiosyncratic benchmarks? Per target column j (random selection, PPCA arm, random20 reps):
realised z-MSE_j (mean over test models, folds, reps, draws) against the model's own predictive variance and against the history uniqueness psi_j.
usage: python -m src.flags RUN_DIR MATRIX SPLIT OUT_DIR   -> flags_summary.csv (per k), flags_columns.csv (per column at k=10)"""
import sys, os, glob, pickle
import numpy as np, pandas as pd
from scipy.stats import spearmanr, norm
from . import infer

run, matrix, split, out = sys.argv[1:5]
KS = (3, 5, 10, 24)
ai = infer.ARMS.index('ppca')
rec = []
for fn in sorted(glob.glob(os.path.join(run, 'fold_*.pkl'))):
    f = pickle.load(open(fn, 'rb')); cols = np.array(f['cols']); nt = len(f['test_models'])
    for rep in f['reps']:
        if not rep['name'].startswith('rand'): continue
        T = rep['T']; err = rep['pred'][:, ai] - f['truth'][:, T][None]          # sets x test x T
        for si, (sel, d, k) in enumerate(rep['sets']):
            if sel != 'random' or k not in KS: continue
            for jj, j in enumerate(T):
                rec.append((f['group'], rep['name'], d, k, cols[j], nt, float((err[si, :, jj] ** 2).mean()), float(rep['psd'][si, jj] ** 2), float(f['psi'][j])))
R = pd.DataFrame(rec, columns=['group', 'rep', 'draw', 'k', 'col', 'n_test', 'mse', 'pvar', 'psi'])
def per_col(d):
    w = d.n_test
    return pd.Series(dict(mse=np.average(d.mse, weights=w), pvar=np.average(d.pvar, weights=w), psi=np.average(d.psi, weights=w), n=len(d)))
def stats(d):
    c = d.groupby('col').apply(per_col, include_groups=False)
    top = lambda s: set(s.index[s >= s.quantile(0.75)])
    return dict(rho_pvar=spearmanr(c.pvar, c.mse)[0], rho_psi=spearmanr(c.psi, c.mse)[0],
                precision_top_quartile=len(top(c.pvar) & top(c.mse)) / len(top(c.mse)),
                share_cols_ratio_gt2=float(((c.mse / c.pvar) > 2).mean()), median_ratio=float((c.mse / c.pvar).median()), n_cols=len(c))
NB = int(os.environ.get('FLAGS_B', 1000))
def fisher_jackknife(est, J, alpha=0.05):
    """Interval for a correlation from the leave-one-family-out jackknife on the Fisher-z scale. It contains the estimate by construction and stays in [-1, 1].
    The family-bootstrap percentile interval (`_lo`/`_hi`) of a Spearman rho near 1 sits below the estimate (resampling families adds noise to the column means and attenuates rho), so it can exclude it."""
    z = np.arctanh(np.clip(J, -0.999999, 0.999999)); n = len(z)
    se = np.sqrt((n - 1) / n * ((z - z.mean()) ** 2).sum()); h = norm.ppf(1 - alpha / 2) * se
    return float(np.tanh(np.arctanh(est) - h)), float(np.tanh(np.arctanh(est) + h)), float(se)
rng = np.random.default_rng(0); rows = []
fams = R.group.unique()
for k, d in R.groupby('k'):
    s = stats(d); B = []
    for _ in range(NB):
        pick = rng.choice(fams, len(fams)); dd = pd.concat([d[d.group == g] for g in pick])
        B.append(stats(dd))
    B = pd.DataFrame(B)
    J = pd.DataFrame([stats(d[d.group != g]) for g in fams])
    r = dict(matrix=matrix, split=split, k=k, **s)
    for c in B:
        r[f'{c}_lo'] = B[c].quantile(.025); r[f'{c}_hi'] = B[c].quantile(.975)          # family-bootstrap percentile interval
    for c in ('rho_pvar', 'rho_psi'):                                                       # rho: Fisher-z jackknife interval beside the percentile one
        r[f'{c}_jk_lo'], r[f'{c}_jk_hi'], r[f'{c}_se_z_jackknife'] = fisher_jackknife(s[c], J[c].values)
        r[f'{c}_boot_median'] = B[c].median()
    rows.append(r)
os.makedirs(out, exist_ok=True)
S = pd.DataFrame(rows); S.to_csv(os.path.join(out, f'flags_summary_{matrix}_{split}.csv'), index=False)
d = R[R.k == 10]; c = d.groupby('col').apply(per_col, include_groups=False)
c['ratio'] = c.mse / c.pvar; c['flag_by_model'] = c.pvar >= c.pvar.quantile(0.75); c['idiosyncratic_realised'] = c.mse >= c.mse.quantile(0.75)
c.insert(0, 'split', split); c.insert(0, 'matrix', matrix); c.reset_index().to_csv(os.path.join(out, f'flags_columns_{matrix}_{split}.csv'), index=False)
print(S.round(3).T.to_string()); print(c.sort_values('ratio', ascending=False).head(6).round(3).to_string())
