import numpy as np
from .data import load
from .models import Model

DATASETS = {  # dataset -> (N explained instances, background size)
    "pima": dict(N=150, b=100), "acs_income": dict(N=200, b=100),
    "acs_employment": dict(N=60, b=50), "german": dict(N=40, b=30),
    "acs_pubcov": dict(N=40, b=30), "arrhythmia": dict(N=30, b=30),
}


def split(dataset, seed, N=None, b=None):
    """Seed-dependent stratified 70/30 train/test split, N explained test instances, b background rows from train."""
    X, y, names, cat = load(dataset)
    cfg = DATASETS[dataset]
    N = N or cfg["N"]
    b = b or cfg["b"]
    rng = np.random.default_rng([seed, 7919])
    tr, te = [], []
    for c in (0, 1):
        idx = rng.permutation(np.where(y == c)[0])
        k = int(round(0.7 * len(idx)))
        tr += list(idx[:k])
        te += list(idx[k:])
    tr, te = rng.permutation(tr), rng.permutation(te)
    inst = te[:N]
    bg = tr[rng.choice(len(tr), b, replace=False)]
    return dict(X=X, y=y, names=names, cat=cat, tr=tr, te=te, inst=inst, bg=bg)


def tabulate(predict, Xi, bg, block=16384):
    """v[i, S] = mean_j f(x_i on S, background_j elsewhere); S bitmask over d features (d <= 20)."""
    N, d = Xi.shape
    nb = len(bg)
    T = np.zeros((N, 2 ** d))
    for lo in range(0, 2 ** d, block):
        S = np.arange(lo, min(lo + block, 2 ** d))
        M = ((S[:, None] >> np.arange(d)) & 1).astype(bool)  # (block, d)
        for i in range(N):
            mix = np.where(M[:, None, :], Xi[i][None, None, :], bg[None, :, :])
            T[i, lo:lo + len(S)] = predict(mix.reshape(-1, d)).reshape(len(S), nb).mean(1)
    return T
