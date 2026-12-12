"""Named dense blocks of the MTEB matrix, defined by rules on the observed mask only (see PREREG.md)."""
import numpy as np, pandas as pd
from mteb_matrix import build_matrix, peel, D


def get_block(name):
    X, T, SD, canon = build_matrix()
    if name == "A":
        cols = list(X.columns)
    elif name == "E":
        d = pd.read_parquet(D + "mteb_long.parquet", columns=["task", "langs"]).drop_duplicates("task").set_index("task").langs
        cols = [t for t in X.columns if d.get(t, "") == "eng-Latn"]
    else:
        raise ValueError(name)
    tr = peel(X[cols].notna().values)
    a, b, f, r, c = tr[-1]
    Xb = X[cols].iloc[r, c]
    Tb = T[cols].iloc[r, c]
    # cost: median evaluation time per task over *all* models that have it (seconds), clipped; positive
    cost = Tb.median().fillna(Tb.median().median()).clip(lower=1.0, upper=1e5).values
    cover = (X[cols].notna().mean().loc[Xb.columns]).values
    return dict(X=Xb.values, models=list(Xb.index), tasks=list(Xb.columns), cost=cost, cover=cover)


def get_sparse(min_models_per_task=40, min_tasks_per_model=30):
    """Setting B: the sparse part of the matrix kept by counts of the observed mask only (iterated to a fixed point)."""
    X, T, SD, canon = build_matrix()
    O = X.notna().values
    r = np.ones(O.shape[0], bool); c = np.ones(O.shape[1], bool)
    while True:
        c2 = O[r].sum(0) >= min_models_per_task
        r2 = O[:, c2].sum(1) >= min_tasks_per_model
        if (c2 == c).all() and (r2 == r).all(): break
        r, c = r2, c2
    Xb = X.iloc[np.where(r)[0], np.where(c)[0]]
    Tb = T.iloc[np.where(r)[0], np.where(c)[0]]
    cost = Tb.median().fillna(Tb.median().median()).clip(lower=1.0, upper=1e5).values
    return dict(X=Xb.values, models=list(Xb.index), tasks=list(Xb.columns), cost=cost, cover=Xb.notna().mean().values)
