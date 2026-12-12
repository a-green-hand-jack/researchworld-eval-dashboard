"""Adaptive (query-by-committee) selection vs one-shot rules, same cells, PPCA inference.
usage: python -m src.adaptive_summary MATRIX SPLIT AGG_DIR EXTRA_PREFIX OUT.csv [--B 1000]
Rows: selection arm curve (family-clustered 95% bootstrap CI) and paired differences adaptive_qbc - {greedyA, random} at the k where adaptive was run. diff > 0: adaptive worse."""
import os, glob, argparse
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ('matrix', 'split', 'agg', 'extra', 'out')]; ap.add_argument('--B', type=int, default=1000)
a = ap.parse_args(); rng = np.random.default_rng(0)
X = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(a.extra + '.shard*.parquet'))])
cols = ['group', 'model', 'rep', 'sel', 'draw', 'k', 'arm', 'mse_z']
E = pd.read_parquet(os.path.join(a.agg, 'errors.parquet'), columns=cols)
E = E[E.rep.str.startswith('rand') & (E.arm == 'ppca') & E.sel.isin(['random', 'greedyA'])]
X = X[X.rep.str.startswith('rand')][cols]
assert X.model.nunique() == E.model.nunique(), (X.model.nunique(), E.model.nunique())
m = pd.concat([E, X]).groupby(['group', 'model', 'sel', 'k'], observed=True).mse_z.mean().reset_index()
ks = sorted(X.k.unique()); m = m[m.k.isin(ks)]


def boot(d):
    g = d.groupby('group').mse_z.agg(['sum', 'count']); s, c = g['sum'].values, g['count'].values
    idx = rng.integers(0, len(s), (a.B, len(s))); bs = np.array([s[i].sum() / c[i].sum() for i in idx])
    return s.sum() / c.sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(s)


rows = []
for (sel, k), d in m.groupby(['sel', 'k'], observed=True):
    mu, lo, hi, nf = boot(d); rows.append(dict(matrix=a.matrix, split=a.split, kind='curve', selection=sel, contrast='', k=k, est=mu, ci_lo=lo, ci_hi=hi, n_models=d.model.nunique(), n_families=nf))
P = m.pivot_table(index=['group', 'model', 'k'], columns='sel', values='mse_z').reset_index()
for ref in ('greedyA', 'random'):
    for k, d in P.groupby('k'):
        d = d.assign(mse_z=d.adaptive_qbc - d[ref]).dropna(subset=['mse_z'])
        mu, lo, hi, nf = boot(d); rows.append(dict(matrix=a.matrix, split=a.split, kind='paired', selection='adaptive_qbc', contrast=f'adaptive_qbc-vs-{ref}', k=k, est=mu, ci_lo=lo, ci_hi=hi, n_models=d.model.nunique(), n_families=nf))
R = pd.DataFrame(rows); R.to_csv(a.out, index=False)
print(R[R.kind == 'paired'].pivot_table(index='k', columns='contrast', values='est').round(4).to_string())
