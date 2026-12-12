"""Shared pieces of the benchmark-subset study: data blocks, selection rules, predictors, metrics.

All selection and prediction uses the training models only. Standardisation is computed on
the training fold, so no test-model score enters any statistic used to predict it.
"""

import numpy as np
import pandas as pd
from scipy.linalg import qr
from scipy.stats import norm

WIDE = "/hutian/work/data/mteb_wide.parquet"
FAMILY = "/hutian/work/data/mteb_task_types.csv"
HELM = "/hutian/work/data/helm_wide.csv"


def complete_block(W, min_models=100):
    """Largest-ish complete submatrix by greedy removal of the sparsest line.

    Maximum complete submatrix is NP-hard; this heuristic is deterministic and reported as such.
    Tasks with fewer than `min_models` observed models are dropped first.
    """
    W = W[W.columns[W.notna().sum() >= min_models]]
    M = W.notna().values
    rows = np.ones(M.shape[0], bool)
    cols = np.ones(M.shape[1], bool)
    while True:
        miss = ~M[np.ix_(rows, cols)]
        if not miss.any():
            break
        rmiss = miss.sum(1)
        cmiss = miss.sum(0)
        ri = np.where(rows)[0]
        ci = np.where(cols)[0]
        if rmiss.max() / cols.sum() >= cmiss.max() / rows.sum():
            rows[ri[rmiss.argmax()]] = False
        else:
            cols[ci[cmiss.argmax()]] = False
    return W.iloc[rows, cols]


def load_block(min_models=100):
    """Primary block: complete submatrix of MTEB models x tasks, with task families attached."""
    W = pd.read_parquet(WIDE)
    B = complete_block(W, min_models=min_models)
    fam = pd.read_csv(FAMILY).set_index("task")["family"]
    families = pd.Series([fam.get(t, "unknown") for t in B.columns], index=B.columns)
    return B, families


def load_helm():
    """Second real matrix (generative LLMs): HELM Lite v1.13.0 core scenarios, complete cases only.

    Ten scenario metrics (the two NaturalQuestions settings count separately). One model has no GSM8K score and is
    dropped, so the block is 90 models x 10 scenarios. Scenario metrics are on different scales, so the
    per-task standardisation in standardise() does the work the MTEB block gets from its common score scale.
    """
    W = pd.read_csv(HELM, index_col=0)
    return W.dropna()


def standardise(Ytr, Yte):
    """Per-task z-scores with mean and sd from the training models only."""
    mu = Ytr.mean(axis=0)
    sd = Ytr.std(axis=0, ddof=1)
    sd = np.where(sd > 0, sd, 1.0)
    return (Ytr - mu) / sd, (Yte - mu) / sd, mu, sd


def rank_normalise(Ytr, Yte):
    """Per-task normal scores: training ranks mapped through the normal quantile function (robustness to the z-scale).

    Test values are mapped by linear interpolation between the training order statistics; values beyond the
    training range take the extreme training score. Only training models enter the map.
    """
    n = Ytr.shape[0]
    Ztr = np.empty(Ytr.shape)
    Zte = np.empty(Yte.shape)
    for j in range(Ytr.shape[1]):
        ranks = pd.Series(Ytr[:, j]).rank().values
        Ztr[:, j] = norm.ppf((ranks - 0.5) / n)
        srt = np.sort(Ytr[:, j])
        Zte[:, j] = np.interp(Yte[:, j], srt, norm.ppf((np.arange(n) + 0.5) / n))
    return Ztr, Zte, None, None


# ---------- selection rules: return an ordering of task indices; prefixes give nested sets ----------

def order_random(Z, rng, **_):
    return rng.permutation(Z.shape[1])


def order_facility(Z, rng=None, **_):
    """Greedy facility location on |correlation|: each task covered by its most correlated selected task."""
    R = np.abs(np.corrcoef(Z, rowvar=False))
    N = R.shape[0]
    cover = np.zeros(N)
    chosen = []
    for _ in range(N):
        gain = np.maximum(cover[:, None], R).sum(axis=0)
        gain[chosen] = -np.inf
        j = int(np.argmax(gain))
        chosen.append(j)
        cover = np.maximum(cover, R[:, j])
    return np.array(chosen)


def _svd_factors(Z, r):
    _, _, Vt = np.linalg.svd(Z, full_matrices=False)
    return Vt[:r].T  # N x r


def order_pivqr(Z, r=5, **_):
    """Column-subset selection: QR with column pivoting on the top-r right singular vectors."""
    V = _svd_factors(Z, r)
    _, _, piv = qr(V.T, pivoting=True)
    return piv


def order_aopt(Z, r=5, **_):
    """Greedy A-optimal design: add the task that most reduces mean leverage sum_j v_j^T (V_S^T V_S)^-1 v_j."""
    V = _svd_factors(Z, r)
    G = V.T @ V
    N = V.shape[0]
    chosen = []
    for _ in range(N):
        best, best_val = None, np.inf
        for j in range(N):
            if j in chosen:
                continue
            idx = chosen + [j]
            Vs = V[idx]
            M = Vs.T @ Vs + 1e-9 * np.eye(r)
            val = np.trace(np.linalg.solve(M, G))
            if val < best_val:
                best, best_val = j, val
        chosen.append(best)
    return np.array(chosen)


def select_kmedoids(Z, k, rng, restarts=5, iters=50, **_):
    """k-medoids on correlation distance, alternating assignment and medoid update (Voronoi iteration)."""
    D = 1.0 - np.abs(np.corrcoef(Z, rowvar=False))
    N = D.shape[0]
    best, best_cost = None, np.inf
    for _ in range(restarts):
        med = rng.choice(N, size=k, replace=False)
        for _ in range(iters):
            assign = np.argmin(D[:, med], axis=1)
            new = med.copy()
            for c in range(k):
                members = np.where(assign == c)[0]
                if len(members) == 0:
                    continue
                within = D[np.ix_(members, members)].sum(axis=1)
                new[c] = members[np.argmin(within)]
            if np.array_equal(np.sort(new), np.sort(med)):
                break
            med = new
        cost = D[:, med].min(axis=1).sum()
        if cost < best_cost:
            best, best_cost = med.copy(), cost
    return np.array(best)


SELECTORS = {
    "random": order_random,
    "facility": order_facility,
    "pivqr": order_pivqr,
    "aopt": order_aopt,
}


# ---------- predictors: map (Ztr, S, z_S of test models) -> predicted z for all tasks ----------

def predict_revealed_mean(Ztr, S, zS, **_):
    """Every task predicted as the mean of the revealed z-scores."""
    m = zS.mean(axis=1, keepdims=True)
    return np.repeat(m, Ztr.shape[1], axis=1)


def predict_ridge(Ztr, S, zS, lam, **_):
    """Multi-output ridge from the revealed tasks to every task, fit on training models."""
    X = Ztr[:, S]
    A = X.T @ X + lam * np.eye(len(S))
    W = np.linalg.solve(A, X.T @ Ztr)  # k x N
    return zS @ W


def predict_knn(Ztr, S, zS, m, **_):
    """Average the m training models closest to the test model on the revealed tasks."""
    d = ((zS[:, None, :] - Ztr[None, :, S]) ** 2).sum(axis=2)  # test x train
    nn = np.argsort(d, axis=1)[:, :m]
    return Ztr[nn].mean(axis=1)


def predict_pair_best(Ztr, S, zS, **_):
    """Each task regressed on its single most correlated revealed task (one-benchmark regression)."""
    R = np.corrcoef(Ztr, rowvar=False)
    sel = S[np.argmax(np.abs(R[:, S]), axis=1)]  # per target, index of revealed task
    out = np.zeros((zS.shape[0], Ztr.shape[1]))
    for j in range(Ztr.shape[1]):
        x = Ztr[:, sel[j]]
        y = Ztr[:, j]
        b = np.cov(x, y, ddof=1)[0, 1] / max(np.var(x, ddof=1), 1e-12)
        a = y.mean() - b * x.mean()
        out[:, j] = a + b * zS[:, list(S).index(sel[j])]
    return out


def predict_lowrank(Ztr, S, zS, r, lam, **_):
    """Rank-r fold-in: fit the test model's latent coefficients on the revealed tasks, then predict all tasks."""
    r = min(r, Ztr.shape[1])
    V = _svd_factors(Ztr, r)  # N x r
    VS = V[S]
    c = np.linalg.solve(VS.T @ VS + lam * np.eye(r), VS.T @ zS.T)  # r x m
    return (V @ c).T


PREDICTORS = {
    "mean_of_revealed": (predict_revealed_mean, {}),
    "ridge": (predict_ridge, {"lam": [0.1, 1.0, 10.0]}),
    "knn": (predict_knn, {"m": [3, 5, 10]}),
    "pair_best": (predict_pair_best, {}),
    "lowrank": (predict_lowrank, {"r": [1, 2, 3, 5, 8], "lam": [1e-3, 1e-1, 1.0]}),
}


def hp_grid(grid):
    keys = list(grid)
    if not keys:
        return [{}]
    import itertools
    return [dict(zip(keys, vals)) for vals in itertools.product(*[grid[k] for k in keys])]


# ---------- metrics ----------

def rmse(pred, true):
    return float(np.sqrt(np.mean((pred - true) ** 2)))


def spearman(pred, true):
    rp = pd.Series(pred).rank().values
    rt = pd.Series(true).rank().values
    if np.std(rp) == 0 or np.std(rt) == 0:
        return np.nan
    return float(np.corrcoef(rp, rt)[0, 1])


OLB = "/hutian/data/olb_train.parquet"
OLB_BENCHMARKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]


def load_olb():
    """Open LLM Leaderboard block: one row per model weights (Model sha), six benchmarks.

    Duplicate rows for the same weights differ only in evaluation precision; the bfloat16 row is kept.
    Returns scores (DataFrame indexed by model sha), and the base model and name for grouping.
    """
    df = pd.read_parquet(OLB)
    df["_bf"] = (df["Precision"] == "bfloat16").astype(int)
    df = df.sort_values("_bf", ascending=False).drop_duplicates("Model sha", keep="first")
    df = df.dropna(subset=OLB_BENCHMARKS)
    Y = df.set_index("Model sha")[OLB_BENCHMARKS]
    meta = df.set_index("Model sha")[["fullname", "Base Model"]]
    return Y, meta


def als_fit(Z, r, lam=1.0, iters=50, seed=0):
    """Rank-r factorisation of a matrix with NaN (missing) cells, by alternating ridge least squares.

    Returns the task loadings V (N x r) and model factors U (M x r). Uses observed cells only.
    """
    rng = np.random.default_rng(seed)
    M, N = Z.shape
    obs = ~np.isnan(Z)
    Zf = np.where(obs, Z, 0.0)
    V = rng.normal(scale=0.1, size=(N, r))
    U = np.zeros((M, r))
    eye = lam * np.eye(r)
    for _ in range(iters):
        for i in range(M):
            o = obs[i]
            Vo = V[o]
            U[i] = np.linalg.solve(Vo.T @ Vo + eye, Vo.T @ Zf[i, o])
        for j in range(N):
            o = obs[:, j]
            Uo = U[o]
            V[j] = np.linalg.solve(Uo.T @ Uo + eye, Uo.T @ Zf[o, j])
    return V, U


def predict_lowrank_missing(Ztr, S, zS, r, lam, **_):
    """Rank-r fold-in trained on a training matrix with missing cells (ALS on observed cells only)."""
    V, _ = als_fit(Ztr, min(r, Ztr.shape[1]), lam=lam)
    VS = V[S]
    c = np.linalg.solve(VS.T @ VS + lam * np.eye(V.shape[1]), VS.T @ zS.T)
    return (V @ c).T
