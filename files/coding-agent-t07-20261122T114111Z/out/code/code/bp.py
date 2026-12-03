"""Benchmark prediction from few items: data loading, splits, IRT, selection and estimators.

All randomness is explicit (numpy Generators seeded from SeedSequence). No dependence on the `benchpred` package.
"""
import os
import numpy as np
import joblib
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import rankdata, kendalltau
from sklearn.linear_model import RidgeCV

DATA = os.environ.get("BP_DATA", "/work/data_raw/")
BENCHES = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math",
           "commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
OPENLLM = BENCHES[:7]
SCHEMES = ["rand", "org", "top"]
NS = [10, 25, 50, 100, 200]
FRAC_T = 0.25

# global hyper-parameters (set from the dev run, see code/dev_tune.py and results/dev_tune.csv)
CFG = dict(d=2, lam_a=0.5, lam_b=0.05, lam_theta=1.0, lam_t=0.1, K=5, mix={10: 0.0, 25: 0.0, 50: 0.25, 100: 0.25, 200: 0.25})


# ----------------------------------------------------------------------------- data
def load_bench(name):
    """Return (Y float32 [M,N] de-duplicated, names list or None, n_removed_duplicates)."""
    Y = np.asarray(joblib.load(DATA + name + ".jbl")).astype(np.float32)
    names = None
    if name in OPENLLM:
        names = list(joblib.load(DATA + name + "_models.jbl"))
        assert len(names) == Y.shape[0]
    seen, keep = set(), []
    for i, r in enumerate(Y.astype(np.uint8)):
        k = r.tobytes()
        if k not in seen:
            seen.add(k)
            keep.append(i)
    nrem = Y.shape[0] - len(keep)
    Y = Y[keep]
    if names is not None:
        names = [names[i] for i in keep]
    return Y, names, nrem


def make_split(Y, names, scheme, split_idx, bench_id):
    """Return (src_idx, tgt_idx). Seeds derived from (bench_id, scheme, split_idx)."""
    M = Y.shape[0]
    rng = np.random.default_rng(np.random.SeedSequence([bench_id, SCHEMES.index(scheme), split_idx, 7]))
    nt = int(round(FRAC_T * M))
    if scheme == "rand":
        perm = rng.permutation(M)
        return np.sort(perm[nt:]), np.sort(perm[:nt])
    if scheme == "org":
        assert names is not None
        orgs = {}
        for i, nm in enumerate(names):
            orgs.setdefault(nm.split("/")[0], []).append(i)
        keys = list(orgs.keys())
        rng.shuffle(keys)
        tgt = []
        for k in keys:
            if len(tgt) >= nt:
                break
            if len(tgt) + len(orgs[k]) <= 1.3 * nt:
                tgt += orgs[k]
        tgt = np.array(sorted(tgt))
        src = np.setdiff1d(np.arange(M), tgt)
        return src, tgt
    if scheme == "top":
        acc = Y.mean(1)
        order = np.argsort(-acc, kind="stable")
        tgt = np.sort(order[:nt])
        rest = order[nt:]
        k = int(round(0.8 * len(rest)))
        src = np.sort(rng.choice(rest, size=k, replace=False))
        return src, tgt
    raise ValueError(scheme)


# ----------------------------------------------------------------------------- IRT
def fit_irt(Ysrc, d, lam_a, lam_b, lam_theta, seed=0, maxiter=200):
    """Multidim 2PL: P(y_mi=1) = sigmoid(theta_m . a_i + b_i), L2-regularised MAP via L-BFGS."""
    M, N = Ysrc.shape
    rng = np.random.default_rng(seed)
    ia = Ysrc.mean(0).clip(0.5 / M, 1 - 0.5 / M)
    b0 = np.log(ia / (1 - ia))
    A0 = 0.1 * rng.standard_normal((N, d))
    # init theta from model accuracy so that the first axis is "ability"
    ma = Ysrc.mean(1)
    th0 = 0.1 * rng.standard_normal((M, d))
    th0[:, 0] = (ma - ma.mean()) / (ma.std() + 1e-9)
    A0[:, 0] = 0.5
    x0 = np.concatenate([th0.ravel(), A0.ravel(), b0])
    Y = Ysrc.astype(np.float64)

    def unpack(x):
        th = x[:M * d].reshape(M, d)
        A = x[M * d:M * d + N * d].reshape(N, d)
        b = x[M * d + N * d:]
        return th, A, b

    def f(x):
        th, A, b = unpack(x)
        z = th @ A.T + b
        # stable logistic NLL: log(1+e^z) - y z
        nll = np.sum(np.logaddexp(0, z) - Y * z)
        R = expit(z) - Y
        reg = 0.5 * (lam_theta * np.sum(th ** 2) + lam_a * np.sum(A ** 2) + lam_b * np.sum(b ** 2))
        g = np.concatenate([(R @ A + lam_theta * th).ravel(), (R.T @ th + lam_a * A).ravel(), R.sum(0) + lam_b * b])
        return nll + reg, g

    res = minimize(f, x0, jac=True, method="L-BFGS-B", options=dict(maxiter=maxiter, maxcor=20))
    th, A, b = unpack(res.x)
    return dict(A=A, b=b, theta=th, nit=res.nit, fun=res.fun)


def map_theta(A_S, b_S, Yt_S, lam, w=None, iters=25):
    """Batched MAP ability for T targets given responses Yt_S [T,n] on items with (A_S [n,d], b_S [n]).
    Optional per-item weights w [n] (default 1)."""
    T, n = Yt_S.shape
    d = A_S.shape[1]
    th = np.zeros((T, d))
    if w is None:
        w = np.ones(n)
    I = np.eye(d)
    for _ in range(iters):
        P = expit(th @ A_S.T + b_S)
        g = ((P - Yt_S) * w) @ A_S + lam * th
        H = np.einsum("tn,nd,ne->tde", P * (1 - P) * w, A_S, A_S) + lam * I
        step = np.linalg.solve(H, g[..., None])[..., 0]
        nrm = np.linalg.norm(step, axis=1, keepdims=True)
        step = step * np.minimum(1.0, 3.0 / np.maximum(nrm, 1e-12))
        th = th - step
        if np.max(np.abs(step)) < 1e-6:
            break
    return th


def pred_all(th, A, b):
    """[T,N] predicted correctness probabilities."""
    return expit(th @ A.T + b)


# ----------------------------------------------------------------------------- selection
def difficulty_order(Ysrc, rng):
    acc = Ysrc.mean(0)
    return np.lexsort((rng.random(acc.shape[0]), acc))  # ascending difficulty, random tie-break


def select_random(N, n, rng):
    S = np.sort(rng.choice(N, size=n, replace=False))
    return S, np.full(n, N / n)


def select_strat(Ysrc, n, rng):
    order = difficulty_order(Ysrc, rng)
    strata = np.array_split(order, n)
    S = np.array([s[rng.integers(len(s))] for s in strata])
    w = np.array([len(s) for s in strata], dtype=float)
    idx = np.argsort(S)
    return S[idx], w[idx]


def select_anchor(Ysrc, n, seed, npc=48):
    """k-means on (PCA-reduced) z-scored item response vectors; anchor = item nearest each centroid; weight = cluster size."""
    from sklearn.cluster import KMeans
    M, N = Ysrc.shape
    Z = (Ysrc - Ysrc.mean(0)) / (Ysrc.std(0) + 1e-3)
    Z = Z.T  # items x models
    k = min(npc, M - 1)
    U, s, Vt = np.linalg.svd(Z - Z.mean(0), full_matrices=False) if N * M < 4e6 else _rsvd(Z, k, seed)
    X = U[:, :k] * s[:k]
    km = KMeans(n_clusters=n, n_init=1, max_iter=40, random_state=seed, tol=1e-3).fit(X)
    S, w = [], []
    for c in range(n):
        mem = np.where(km.labels_ == c)[0]
        if len(mem) == 0:
            continue
        j = mem[np.argmin(((X[mem] - km.cluster_centers_[c]) ** 2).sum(1))]
        S.append(j)
        w.append(len(mem))
    S, w = np.array(S), np.array(w, dtype=float)
    idx = np.argsort(S)
    return S[idx], w[idx]


def _rsvd(Z, k, seed):
    from sklearn.utils.extmath import randomized_svd
    U, s, Vt = randomized_svd(Z - Z.mean(0), n_components=k, n_iter=3, random_state=seed)
    return U, s, Vt


def select_info(irt, n):
    A, b, th = irt["A"], irt["b"], irt["theta"]
    P = expit(th @ A.T + b)
    info = (A ** 2).sum(1) * (P * (1 - P)).mean(0)
    S = np.sort(np.argsort(-info)[:n])
    return S, np.full(n, len(b) / n)


# ----------------------------------------------------------------------------- estimators
def est_wmean(Yt_S, w):
    N = w.sum()
    return (Yt_S * w).sum(1) / N


def est_irt_obs_pred(Yt_S, S, th, irt):
    """(1/N)[sum_S y + sum_{not S} p_hat] with p_hat from the MAP ability th."""
    A, b = irt["A"], irt["b"]
    N = len(b)
    P = pred_all(th, A, b)
    mask = np.ones(N, bool)
    mask[S] = False
    return (Yt_S.sum(1) + P[:, mask].sum(1)) / N


def est_cv(Yt_S, S, w, A, b, lam_t, K, rng, bmode):
    """Model-assisted control-variate estimator with cross-fitted IRT predictions.
    returns dict name->estimate for bmode in {'diff' (b=1), 'reg' (b hat in [0,1])}."""
    T, n = Yt_S.shape
    N = len(b)
    Kf = min(K, n)
    perm = rng.permutation(n)
    folds = np.array_split(perm, Kf)
    Pall = np.zeros(T)
    Pcf = np.zeros((T, n))
    for f in folds:
        tr = np.setdiff1d(np.arange(n), f)
        th = map_theta(A[S[tr]], b[S[tr]], Yt_S[:, tr], lam_t, w=None)
        Pall += expit(th @ A.T + b).mean(1) / Kf
        Pcf[:, f] = expit(th @ A[S[f]].T + b[S[f]])
    wn = w / w.sum()
    ybar = Yt_S @ wn
    Pbar_S = Pcf @ wn
    diff = Pall - Pbar_S
    out = {}
    if "shrink" in bmode:
        # IRT prediction (full-sample fit) + shrunken bias correction: gamma = delta^2 / (delta^2 + se^2)
        th = map_theta(A[S], b[S], Yt_S, lam_t)
        resid = Yt_S - Pcf
        delta = resid @ wn
        se2 = ((resid - delta[:, None]) ** 2 * wn).sum(1) / n * max(1 - n / N, 0.0)
        gam = delta ** 2 / np.maximum(delta ** 2 + se2, 1e-18)
        mask = np.ones(N, bool)
        mask[S] = False
        irt_full = (Yt_S.sum(1) + expit(th @ A[:, :].T + b)[:, mask].sum(1)) / N
        out["shrink"] = irt_full + gam * delta
    if "diff" in bmode:
        out["diff"] = ybar + diff
    if "reg" in bmode:
        yc = Yt_S - ybar[:, None]
        pc = Pcf - Pbar_S[:, None]
        cov = (pc * yc * wn).sum(1)
        var = (pc * pc * wn).sum(1)
        bh = np.where(var > 1e-12, cov / np.maximum(var, 1e-12), 0.0).clip(0, 1)
        out["reg"] = ybar + bh * diff
    return out


def est_ridge(Ysrc, S, Yt_S):
    X = Ysrc[:, S]
    y = Ysrc.mean(1)
    m = RidgeCV(alphas=np.logspace(-2, 3, 11)).fit(X, y)
    return m.predict(Yt_S).clip(0, 1)


# ----------------------------------------------------------------------------- metrics
def metrics(est, truth):
    e = est - truth
    mae = np.abs(e).mean()
    rmse = np.sqrt((e ** 2).mean())
    bias = e.mean()
    if np.ptp(est) < 1e-12 or np.ptp(truth) < 1e-12:
        rho, tau, degen = 0.0, 0.0, 1
    else:
        rho = np.corrcoef(rankdata(est), rankdata(truth))[0, 1]
        tau = kendalltau(est, truth).statistic
        degen = 0
    return mae, rmse, bias, rho, tau, degen
