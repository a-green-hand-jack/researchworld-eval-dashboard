"""Interventional Shapley game, explainer arms and exact references.

Game: players = original features (groups of encoded columns); v(S) = mean over m background rows of
f(hybrid row with columns of S from x and the rest from the background row).
Budget unit = number of distinct coalitions evaluated (each costs m model evaluations).
"""
import itertools, numpy as np
from scipy.special import binom


class Game:
    def __init__(self, P, x, chunk_rows=400_000):
        self.P, self.x, self.d = P, x, P.d
        self.bg, self.G, self.f = P.bg, P.G, P.model.f
        self.m, self.p = len(self.bg), P.p
        self.fx = float(self.f(x[None])[0])
        self.v0 = float(self.f(self.bg).mean())
        self.chunk = max(1, chunk_rows // self.m)
        self.n_evals = 0  # coalitions evaluated (distinct v calls)

    def v(self, M):
        """M: (S,d) 0/1 coalition matrix -> (S,) values."""
        M = np.asarray(M, dtype=bool)
        out = np.empty(len(M))
        for a in range(0, len(M), self.chunk):
            C = (M[a:a + self.chunk].astype(np.float32) @ self.G.astype(np.float32)) > 0.5  # (s,p)
            H = np.where(C[:, None, :], self.x[None, None, :], self.bg[None, :, :])
            out[a:a + self.chunk] = self.f(H.reshape(-1, self.p)).reshape(len(C), self.m).mean(1)
        self.n_evals += len(M)
        return out

    def vfun01(self, A):
        """g(A) for the library explainers: A in [0,1]^d, thresholded."""
        return self.v(np.asarray(A) > 0.5)


# ------------------------------------------------------------------ exact references
def exact_enumeration(game, max_d=20):
    """Exact Shapley values of the game by full enumeration of 2^d coalitions (d <= max_d)."""
    d = game.d
    assert d <= max_d
    N = 1 << d
    ids = np.arange(N)
    bits = ((ids[:, None] >> np.arange(d)) & 1).astype(bool)
    vals = np.empty(N)
    vals[0], vals[N - 1] = game.v0, game.fx
    step = 1 << 16
    for a in range(1, N - 1, step):
        b = min(N - 1, a + step)
        vals[a:b] = game.v(bits[a:b])
    game.n_evals -= 0
    size = bits.sum(1)
    from math import factorial
    w = np.array([factorial(k) * factorial(d - k - 1) / factorial(d) for k in range(d)])
    phi = np.zeros(d)
    for i in range(d):
        without = ids[~bits[:, i]]
        phi[i] = (w[size[without]] * (vals[without | (1 << i)] - vals[without])).sum()
    return phi


def exact_enumeration_mlp(P, x, cs=2048):
    """Exact Shapley values of the game for a ReLU MLP: layer 1 is additive in the coalition, so the hybrid
    pre-activations are built as base_b + mask @ A_b (A_b[j] = group-j contribution of (x - bg_b)); 2^d coalitions."""
    d, m = P.d, len(P.bg)
    W, b = P.model.W, P.model.b
    xx = x.astype(np.float32); bgf = P.bg.astype(np.float32)
    h1 = W[0].shape[1]
    A = np.zeros((d, m, h1), np.float32)
    for j in range(d):
        cols = P.G[j]
        A[j] = ((xx[cols][None, :] - bgf[:, cols]) @ W[0][cols])
    base = bgf @ W[0] + b[0]                       # (m,h1): the all-background pre-activation
    Af = A.transpose(0, 1, 2).reshape(d, m * h1)
    N = 1 << d
    vals = np.empty(N)
    ids = np.arange(N)
    for a in range(0, N, cs):
        mk = ((ids[a:a + cs, None] >> np.arange(d)) & 1).astype(np.float32)   # (cs,d)
        h = (mk @ Af).reshape(len(mk), m, h1) + base[None]
        np.maximum(h, 0, out=h)
        h = h.reshape(-1, h1)
        for i in range(1, len(W) - 1):
            h = np.maximum(h @ W[i] + b[i], 0)
        out = (h @ W[-1] + b[-1])[:, 0].reshape(len(mk), m)
        vals[a:a + cs] = out.mean(1)
    bits = ((ids[:, None] >> np.arange(d)) & 1).astype(bool)
    size = bits.sum(1)
    from math import factorial
    w = np.array([factorial(k) * factorial(d - k - 1) / factorial(d) for k in range(d)])
    phi = np.zeros(d)
    for i in range(d):
        without = ids[~bits[:, i]]
        phi[i] = (w[size[without]] * (vals[without | (1 << i)] - vals[without])).sum()
    return phi


def exact_linear(P, x):
    """Closed form for a logistic-regression logit with grouped one-hot columns."""
    w = P.model.est.coef_[0]
    contrib = w * (x - P.bg.mean(0))
    return np.array([contrib[P.G[j]].sum() for j in range(P.d)])


_tree_cache = {}


def exact_tree(P, X):
    """Interventional TreeSHAP (one column per player; trees use the ordinal encoding)."""
    import shap
    key = id(P)
    if key not in _tree_cache:
        _tree_cache[key] = shap.TreeExplainer(P.model.est, data=P.bg, feature_perturbation="interventional", model_output="raw")
    phi = _tree_cache[key].shap_values(X, check_additivity=False)
    return phi[..., 1] if (isinstance(phi, np.ndarray) and phi.ndim == 3) else phi


def exact_phi(P, X, how=None):
    """Exact reference for rows of X (n,p) if available cheaply; returns (n,d) or None."""
    k, d = P.kind, P.d
    if k == "lr":
        return np.array([exact_linear(P, x) for x in X])
    if k in ("rf", "gbdt"):
        phi = exact_tree(P, X)
        if isinstance(phi, list): phi = phi[1]
        return np.asarray(phi)
    if d <= 20:
        return np.array([exact_enumeration_mlp(P, x) for x in X])
    return None


# ------------------------------------------------------------------ estimators
def kernel_shap_paired(game, s, rng, return_extra=False):
    """Kernel SHAP as shipped in `shap` (size-stratified enumeration, then weighted paired sampling), l1_reg=0.
    s = number of distinct coalitions evaluated (capped at 2^d - 2)."""
    d = game.d
    s = int(min(s, 2 ** d - 2))
    n_sizes = int(np.ceil((d - 1) / 2.0)); n_pair = int(np.floor((d - 1) / 2.0))
    wv = np.array([(d - 1.0) / (i * (d - i)) for i in range(1, n_sizes + 1)])
    wv[:n_pair] *= 2; wv /= wv.sum()
    masks, weights = [], []
    left = s; rem = wv.copy(); nfull = 0
    for k in range(1, n_sizes + 1):
        nsub = binom(d, k) * (2 if k <= n_pair else 1)
        if left * rem[k - 1] / nsub >= 1 - 1e-8:
            nfull += 1; left -= nsub
            if rem[k - 1] < 1: rem = rem / (1 - rem[k - 1])
            w = wv[k - 1] / binom(d, k) / (2 if k <= n_pair else 1)
            for c in itertools.combinations(range(d), k):
                m = np.zeros(d, bool); m[list(c)] = True
                masks.append(m); weights.append(w)
                if k <= n_pair:
                    masks.append(~m); weights.append(w)
        else:
            break
    nfixed = len(masks)
    samples_left = s - nfixed
    if nfull != n_sizes and samples_left > 0:
        rw = wv.copy(); rw[:n_pair] /= 2; rw = rw[nfull:]; rw /= rw.sum()
        inds = rng.choice(len(rw), 4 * samples_left + 8, p=rw)
        used = {}; pos = 0
        while samples_left > 0 and pos < len(inds):
            k = inds[pos] + nfull + 1; pos += 1
            m = np.zeros(d, bool); m[rng.permutation(d)[:k]] = True
            key = m.tobytes(); new = key not in used
            if new:
                used[key] = len(masks); samples_left -= 1; masks.append(m); weights.append(1.0)
            else:
                weights[used[key]] += 1.0
            if samples_left > 0 and k <= n_pair:
                if new:
                    samples_left -= 1; masks.append(~m); weights.append(1.0)
                else:
                    weights[used[key] + 1] += 1.0
        w = np.array(weights); w[nfixed:] *= wv[nfull:].sum() / w[nfixed:].sum(); weights = list(w)
    M = np.array(masks); W = np.array(weights)
    y = game.v(M) - game.v0
    phi, sing = _solve_efficient(M.astype(float), W, y, game.fx - game.v0, return_flag=True)
    if return_extra:
        return phi, dict(M=M, W=W, y=y, singular=sing)
    return phi


SING_COND = 1e12


def _solve_efficient(M, W, y, total, return_flag=False):
    """Efficiency-constrained weighted least squares (the Kernel SHAP normal equations, last feature eliminated).
    When the normal matrix is numerically singular (cond > SING_COND: some features are not identified by the sampled
    coalitions; ~20% of runs at a budget of 2d) the minimum-norm least-squares solution is used, as shap does when
    `np.linalg.solve` raises; `solve` itself returns LAPACK noise (sometimes 1e14) for such matrices without raising."""
    d = M.shape[1]
    y2 = y - M[:, -1] * total
    X = M[:, :-1] - M[:, [-1]]
    WX = W[:, None] * X
    A = X.T @ WX
    sing = bool(np.linalg.cond(A) > SING_COND)
    if sing:
        w = np.linalg.lstsq(A, WX.T @ y2, rcond=1e-12)[0]
    else:
        try:
            w = np.linalg.solve(A, WX.T @ y2)
        except np.linalg.LinAlgError:
            w = np.linalg.lstsq(A, WX.T @ y2, rcond=1e-12)[0]; sing = True
    phi = np.append(w, total - w.sum())
    return (phi, sing) if return_flag else phi


def permutation_antithetic(game, s, rng):
    """Permutation sampling with antithetic (reversed) pairs. A pair costs 2(d-1) coalitions;
    s coalitions buy max(1, s // (2(d-1))) pairs. Returns the average marginal contributions."""
    d = game.d
    npairs = max(1, int(s // (2 * (d - 1))))
    perms = np.array([rng.permutation(d) for _ in range(npairs)])
    perms = np.concatenate([perms, perms[:, ::-1]])  # (2*npairs, d)
    # prefix coalitions of size 1..d-1 for each ordering
    masks = np.zeros((len(perms), d - 1, d), bool)
    for r, pm in enumerate(perms):
        c = np.zeros(d, bool)
        for j in range(d - 1):
            c[pm[j]] = True; masks[r, j] = c
    flat = masks.reshape(-1, d)
    vals = game.v(flat).reshape(len(perms), d - 1)
    chain = np.concatenate([np.full((len(perms), 1), game.v0), vals, np.full((len(perms), 1), game.fx)], axis=1)
    inc = np.diff(chain, axis=1)  # (n, d) marginal gain at position j
    phi = np.zeros(d)
    for r, pm in enumerate(perms):
        phi[pm] += inc[r]
    return phi / len(perms)


def mc_sampling_plain(game, s, rng):
    """Plain Monte-Carlo permutation sampling without antithetic pairs; a permutation costs d-1 coalitions."""
    d = game.d
    n = max(1, int(s // (d - 1)))
    phi = np.zeros(d)
    perms = np.array([rng.permutation(d) for _ in range(n)])
    masks = np.zeros((n, d - 1, d), bool)
    for r, pm in enumerate(perms):
        c = np.zeros(d, bool)
        for j in range(d - 1):
            c[pm[j]] = True; masks[r, j] = c
    vals = game.v(masks.reshape(-1, d)).reshape(n, d - 1)
    chain = np.concatenate([np.full((n, 1), game.v0), vals, np.full((n, 1), game.fx)], axis=1)
    inc = np.diff(chain, axis=1)
    for r, pm in enumerate(perms):
        phi[pm] += inc[r]
    return phi / n


# ------------------------------------------------------------------ practitioner defaults (library as shipped)
def lib_kernel_default(game, seed, nsamples="auto", l1_reg="num_features(10)"):
    import shap
    np.random.seed(seed)
    ex = shap.KernelExplainer(game.vfun01, np.zeros((1, game.d)))
    phi = ex.shap_values(np.ones((1, game.d)), nsamples=nsamples, l1_reg=l1_reg, silent=True)
    return np.asarray(phi).reshape(-1)


def lib_permutation_default(game, seed, max_evals=500):
    import shap
    ex = shap.PermutationExplainer(game.vfun01, shap.maskers.Independent(np.zeros((1, game.d)), max_samples=1), seed=seed)
    out = ex(np.ones((1, game.d)), max_evals=max_evals, silent=True)
    return np.asarray(out.values).reshape(-1)
