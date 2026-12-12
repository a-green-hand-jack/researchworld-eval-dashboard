import numpy as np
from scipy.special import logsumexp


def forward_backward(obs_list, pi, A, B):
    """Scaled forward-backward over a list of sequences.
    Returns total loglik, per-seq loglik, gammas, summed xi, initial gamma sum, emission counts."""
    K, V = B.shape
    ll_seq, gammas = [], []
    xi_sum = np.zeros((K, K))
    init = np.zeros(K)
    emit = np.zeros((K, V))
    for o in obs_list:
        T = len(o)
        Bo = B[:, o].T  # T,K
        al = np.empty((T, K)); c = np.empty(T)
        a = pi * Bo[0]; c[0] = a.sum(); al[0] = a / c[0]
        for t in range(1, T):
            a = (al[t - 1] @ A) * Bo[t]
            c[t] = a.sum(); al[t] = a / c[t]
        be = np.empty((T, K)); be[-1] = 1.0
        for t in range(T - 2, -1, -1):
            be[t] = (A @ (Bo[t + 1] * be[t + 1])) / c[t + 1]
        g = al * be
        g /= g.sum(1, keepdims=True)
        # xi sum: sum_t al[t]_i A_ij Bo[t+1]_j be[t+1]_j / c[t+1]
        xi_sum += A * (al[:-1].T @ (Bo[1:] * be[1:] / c[1:, None]))
        init += g[0]
        emit += g.T @ np.eye(V)[o]
        ll_seq.append(np.log(c).sum()); gammas.append(g)
    return float(sum(ll_seq)), ll_seq, gammas, xi_sum, init, emit


def loglik(obs_list, pi, A, B):
    tot = 0.0
    for o in obs_list:
        Bo = B[:, o].T
        a = pi * Bo[0]; s = a.sum(); tot += np.log(s); a /= s
        for t in range(1, len(o)):
            a = (a @ A) * Bo[t]; s = a.sum(); tot += np.log(s); a /= s
    return tot


def init_params(obs_list, K, V, rng):
    # init emissions from random sparse-ish dirichlet around the marginal, A sticky-ish
    allo = np.concatenate(obs_list)
    marg = np.bincount(allo, minlength=V) + 1.0
    marg /= marg.sum()
    B = rng.dirichlet(np.full(V, 0.3), size=K) * 0.7 + 0.3 * marg
    B /= B.sum(1, keepdims=True)
    A = rng.dirichlet(np.ones(K), size=K) + 2.0 * np.eye(K) * rng.uniform(0, 1)
    A /= A.sum(1, keepdims=True)
    pi = rng.dirichlet(np.ones(K) * 5)
    return pi, A, B


def fit_em(obs_list, K, V, rng, max_iter=500, tol=1e-7, eps=1e-3, init=None):
    """EM with small Dirichlet smoothing (pseudocount eps) so no probability is exactly zero."""
    if init is None:
        pi, A, B = init_params(obs_list, K, V, rng)
    else:
        pi, A, B = init['pi'].copy(), init['A'].copy(), init['B'].copy()
    prev = None; tr = []
    for it in range(max_iter):
        ll, _, _, xi, init0, emit = forward_backward(obs_list, pi, A, B)
        n = sum(len(o) for o in obs_list)
        obj = ll / n
        rel = np.nan if prev is None else (obj - prev) / abs(prev)
        tr.append((it, obj, rel))
        if prev is not None and abs(obj - prev) < tol * max(1, abs(prev)) * 1.0 and it > 5:
            break
        prev = obj
        A = xi + eps; A /= A.sum(1, keepdims=True)
        B = emit + eps; B /= B.sum(1, keepdims=True)
        pi = init0 + eps; pi /= pi.sum()
    ll = loglik(obs_list, pi, A, B)
    return dict(pi=pi, A=A, B=B, ll=ll, trace=tr)
