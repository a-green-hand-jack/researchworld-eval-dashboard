"""Equal-budget curves and paired differences for src.costaware outputs. usage: python -m src.costaware_summary MATRIX SPLIT EXTRA_PREFIX OUT.csv [--B 1000]
Rows (fill = prefix | skip, see src.costaware): kind=curve (selector error at each budget, family-clustered 95% bootstrap CI; mean k and mean cost used) and kind=paired (costA - greedyA, costA - random; diff < 0: cost-aware better).
random = mean over its 20 draws before averaging over models."""
import glob, argparse
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ('matrix', 'split', 'extra', 'out')]; ap.add_argument('--B', type=int, default=1000)
a = ap.parse_args(); rng = np.random.default_rng(0)
X = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(a.extra + '.shard*.parquet'))])
m = X.groupby(['group', 'model', 'sel', 'fill', 'budget'], observed=True)[['mse_z', 'mse_raw', 'k', 'cost_used']].mean().reset_index()


def boot(d, col='mse_z'):
    g = d.groupby('group')[col].agg(['sum', 'count']); s, c = g['sum'].values, g['count'].values
    idx = rng.integers(0, len(s), (a.B, len(s))); bs = np.array([s[i].sum() / c[i].sum() for i in idx])
    return s.sum() / c.sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(s)


rows = []
for (sel, fill, B), d in m.groupby(['sel', 'fill', 'budget'], observed=True):
    mu, lo, hi, nf = boot(d)
    rows.append(dict(matrix=a.matrix, split=a.split, kind='curve', fill=fill, selection=sel, contrast='', budget=B, est=mu, ci_lo=lo, ci_hi=hi, mean_k=d.k.mean(), mean_cost_used=d.cost_used.mean(),
                     n_models=d.model.nunique(), n_families=nf))
P = m.pivot_table(index=['group', 'model', 'fill', 'budget'], columns='sel', values='mse_z').reset_index()
for ref in ('greedyA', 'random'):
    for (fill, B), d in P.groupby(['fill', 'budget']):
        d = d.assign(mse_z=d.costA - d[ref]); mu, lo, hi, nf = boot(d)
        rows.append(dict(matrix=a.matrix, split=a.split, kind='paired', fill=fill, selection='costA', contrast=f'costA-vs-{ref}', budget=B, est=mu, ci_lo=lo, ci_hi=hi, n_models=d.model.nunique(), n_families=nf))
R = pd.DataFrame(rows); R.to_csv(a.out, index=False)
print(R[R.kind == 'curve'].pivot_table(index=['fill', 'budget'], columns='selection', values='est').round(3).to_string())
print(R[R.kind == 'paired'].pivot_table(index=['fill', 'budget'], columns='contrast', values='est').round(3).to_string())
