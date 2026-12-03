"""Curves and paired differences for the post-hoc extra arms (knn, iterimp) next to the main arms on the same cells.
usage: python -m src.extra_summary MATRIX SPLIT AGG_DIR EXTRA_PREFIX OUT_DIR [--B 1000]   (EXTRA_PREFIX.shard*.parquet from src.extra_arms)
Writes extra_arms_<matrix>_<split>.csv and extra_arms_paired_<matrix>_<split>.csv. Random20 target sets only; diff = A - B (positive: A worse)."""
import sys, os, glob, argparse
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('matrix'); ap.add_argument('split'); ap.add_argument('agg'); ap.add_argument('extra'); ap.add_argument('out'); ap.add_argument('--B', type=int, default=1000)
a = ap.parse_args(); rng = np.random.default_rng(0)
X = pd.concat([pd.read_parquet(f) for pre in a.extra.split(',') for f in sorted(glob.glob(pre + '.shard*.parquet'))])
E = pd.read_parquet(os.path.join(a.agg, 'errors.parquet'), columns=['group', 'model', 'rep', 'sel', 'draw', 'k', 'arm', 'mse_z'])
E = E[E.rep.str.startswith('rand') & E.sel.isin(['random', 'greedyA']) & E.arm.isin(['colmean', 'offset', 'ridge', 'softimp', 'ppca'])]
X = X[X.rep.str.startswith('rand')][E.columns]
A = pd.concat([E, X])
# the extra arms must cover the same test models and cells as the main arms
n_models = X.model.nunique(); assert n_models == E.model.nunique(), (n_models, E.model.nunique())
m = A.groupby(['group', 'model', 'sel', 'arm', 'k'], observed=True).mse_z.mean().reset_index()


def boot(S_, C_):
    idx = rng.integers(0, len(S_), (a.B, len(S_)))
    return np.array([S_[i].sum() / C_[i].sum() for i in idx])


rows = []
for (sel, arm, k), d in m.groupby(['sel', 'arm', 'k'], observed=True):
    g = d.groupby('group').mse_z.agg(['sum', 'count']); bs = boot(g['sum'].values, g['count'].values)
    rows.append(dict(matrix=a.matrix, split=a.split, selection=sel, inference=arm, k=k, err_mean=g['sum'].sum() / g['count'].sum(),
                     ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), n_models=int(g['count'].max() if False else d.model.nunique()), n_families=int(len(g))))
pd.DataFrame(rows).to_csv(os.path.join(a.out, f'extra_arms_{a.matrix}_{a.split}.csv'), index=False)
prow = []
for sel in ('random', 'greedyA'):
    for A_, B_ in (('knn', 'ppca'), ('iterimp', 'ppca'), ('ppca_nscore', 'ppca'), ('knn', 'ridge'), ('iterimp', 'ridge'), ('ppca_nscore', 'ridge'), ('knn', 'colmean'), ('iterimp', 'colmean'), ('knn', 'ppca_nscore'), ('ppca_logit', 'ppca'), ('ppca_logit', 'ridge')):
        da = m[(m.sel == sel) & (m.arm == A_)].set_index(['group', 'model', 'k']).mse_z
        db = m[(m.sel == sel) & (m.arm == B_)].set_index(['group', 'model', 'k']).mse_z
        D = (da - db).dropna().reset_index()
        for k, d in D.groupby('k'):
            g = d.groupby('group').mse_z.agg(['sum', 'count']); bs = boot(g['sum'].values, g['count'].values)
            prow.append(dict(matrix=a.matrix, split=a.split, selection=sel, pair=f'{A_}-vs-{B_}', k=k, diff=g['sum'].sum() / g['count'].sum(),
                             ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), n_models=int(d.model.nunique())))
pd.DataFrame(prow).to_csv(os.path.join(a.out, f'extra_arms_paired_{a.matrix}_{a.split}.csv'), index=False)
print(pd.DataFrame(rows).pivot_table(index=['selection', 'k'], columns='inference', values='err_mean').round(3).to_string())
