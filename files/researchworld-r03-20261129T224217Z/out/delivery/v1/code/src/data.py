"""Loading of the matrices built by scripts/02_build_matrices.py and 03_build_oll.py, with model metadata used only for
splits (dates, organisations) and for cost / coverage vectors."""
import os, json
import numpy as np, pandas as pd

TAB = os.environ.get('BENCH_TABLES', '/hutian/data/tables')
MAT = os.environ.get('BENCH_MATRICES', '/hutian/data/matrices')


def org_of(model_dir):
    return model_dir.split('__')[0] if '__' in model_dir else model_dir.split('/')[0]


def load_mteb(setting='A'):
    S = pd.read_parquet(os.path.join(MAT, f'mteb_{setting}_score.parquet'))
    T = pd.read_parquet(os.path.join(MAT, f'mteb_{setting}_time.parquet')).reindex(index=S.index, columns=S.columns)
    full = pd.read_parquet(os.path.join(MAT, 'mteb_full_score.parquet'))
    cover = full.notna().mean(0).reindex(S.columns).values
    mm = pd.read_parquet(os.path.join(TAB, 'mteb_models.parquet')).drop_duplicates('model_dir', keep='last').set_index('model_dir')
    date = pd.to_datetime(mm.get('release_date'), errors='coerce').reindex(S.index)
    tk = pd.read_csv(os.path.join(MAT, 'mteb_tasks_kept.csv')).set_index('task').reindex(S.columns)
    return dict(X=S.values.astype(float), models=list(S.index), tasks=list(S.columns), cost=T.values.astype(float),
                cover=cover, date=date.values, org=np.array([org_of(m) for m in S.index]), types=tk['type'].fillna('NA').values,
                meta=mm.reindex(S.index))


def load_oll():
    d = pd.read_parquet(os.path.join(MAT, 'oll_old_score.parquet')).set_index('model')
    tasks = [c for c in d.columns if c not in ('date', 'model_sha', 'model_size', 'model_dtype', 'eval_time')]
    X = d[tasks].values.astype(float)
    return dict(X=X, models=list(d.index), tasks=tasks, cost=np.full(X.shape[1], 1.0), cover=np.ones(X.shape[1]),
                date=pd.to_datetime(d['date'].str[:10], errors='coerce').values, org=np.array([org_of(m) for m in d.index]),
                types=np.array(['mmlu' if 'hendrycks' in t else t for t in tasks]), meta=d)


def make_splits(kind, D, rep, folds=5, rng=None):
    """Yield (id, itr, ite).  random: shuffled K-fold over models; family: K-fold over organisations (no organisation
    in both history and test); temporal: history = earliest fraction, test = the next 20% by date."""
    M = len(D['models'])
    if kind == 'random':
        perm = np.random.default_rng(1000 + rep).permutation(M)
        parts = np.array_split(perm, folds)
        for f in range(folds):
            yield f'random_r{rep}_f{f}', np.sort(np.concatenate([parts[g] for g in range(folds) if g != f])), np.sort(parts[f])
    elif kind == 'family':
        rg = np.random.default_rng(2000 + rep)
        orgs, inv = np.unique(D['org'], return_inverse=True)
        sizes = np.bincount(inv)
        order = rg.permutation(len(orgs)); order = order[np.argsort(-sizes[order], kind='stable')]
        load = np.zeros(folds); fold_of = np.zeros(len(orgs), int)
        for o in order:
            f = int(np.argmin(load + rg.random(folds) * 1e-6)); fold_of[o] = f; load[f] += sizes[o]
        mf = fold_of[inv]
        for f in range(folds):
            yield f'family_r{rep}_f{f}', np.where(mf != f)[0], np.where(mf == f)[0]
    elif kind == 'temporal':
        dt = pd.to_datetime(D['date'])
        ok = np.where(~pd.isna(dt))[0]
        o = ok[np.argsort(dt[ok].values, kind='stable')]
        n = len(o)
        for c in (0.5, 0.65, 0.8):
            a = int(c * n); b = min(n, a + int(0.2 * n))
            yield f'temporal_c{int(c*100)}', np.sort(o[:a]), np.sort(o[a:b])
    else:
        raise ValueError(kind)
