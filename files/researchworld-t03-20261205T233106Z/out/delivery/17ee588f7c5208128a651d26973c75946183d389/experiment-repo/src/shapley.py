"""Shapley value game, estimators and references.

Game (Brief section 1/3): players = original attributes (d columns of the raw row);
v(S) = mean_k f(x_S, b_k,~S) over a background of K rows (interventional / marginal value function,
Chen et al. 2020). Budget B = number of rows passed to the model, counted by models.Counted.
"""
import itertools
import numpy as np
from math import factorial

# ---------------------------------------------------------------- value function

def coalition_values(f, x, bg, masks, max_rows=200_000):
    """v(S) for each boolean mask row (m, d): mean over bg of f(where(S, x, bg)). Costs m*K rows."""
    m, d = masks.shape
    K = bg.shape[0]
    out = np.empty(m)
    step = max(1, max_rows // K)
    for a in range(0, m, step):
        mk = masks[a:a + step]
        Xs = np.where(mk[:, None, :], x[None, None, :], bg[None, :, :]).reshape(-1, d)
        out[a:a + step] = f(Xs).reshape(len(mk), K).mean(1)
    return out


# ---------------------------------------------------------------- exact references

def exact_enum(f, x, bg, max_rows=200_000):
    """Exact Shapley values of the game by enumerating all 2^d coalitions (d <= ~20)."""
    d = len(x)
    n = 1 << d
    bits = ((np.arange(n)[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)
    v = coalition_values(f, x, bg, bits, max_rows)
    size = bits.sum(1)
    w = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    idx = np.arange(n)
    phi = np.empty(d)
    for i in range(d):
        without = idx[~bits[:, i]]
        phi[i] = np.sum(w[size[without]] * (v[without | (1 << i)] - v[without]))
    return phi


def lr_closed_form(model, x, bg):
    """Exact interventional Shapley of the log-odds of a logistic regression: attribute j contributes
    sum over its encoded columns of w_c * (enc(x)_c - mean_k enc(b_k)_c)."""
    slices, w = model.attr_weights()
    ex, eb = model.enc(x[None])[0], model.enc(bg).mean(0)
    return np.array([np.dot(w[s], ex[s] - eb[s]) for s in slices])


def tree_shap(model, x, bg):
    """Exact interventional TreeSHAP for RF (probability) / XGB (margin). shap.TreeExplainer silently keeps
    only 100 background rows, so a larger background is split into chunks of <= 100 rows and the chunk
    results are averaged with weights = chunk sizes (exact: the game is linear in the background)."""
    import shap
    K = len(bg)
    nch = int(np.ceil(K / 100))
    out = 0.0
    for ch in np.array_split(np.arange(K), nch):
        ex = shap.TreeExplainer(model.clf, data=bg[ch], feature_perturbation="interventional", model_output="raw")
        sv = np.asarray(ex.shap_values(x[None], check_additivity=False))
        if model.name == "rf":
            sv = sv[0, :, 1] if sv.ndim == 3 else sv[1][0]
        else:
            sv = sv[0]
        out = out + sv * len(ch)
    return out / K


# ---------------------------------------------------------------- estimators

def _kernel_sizes(d):
    s = np.arange(1, d)
    p = (d - 1.0) / (s * (d - s))
    return s, p / p.sum()


def _solve_constrained(Z, y, v0, fx):
    """Least squares for phi with sum(phi) = fx - v0. Z: (m,d) 0/1, y: v(S)-v0."""
    d = Z.shape[1]
    tot = fx - v0
    A = Z[:, :-1] - Z[:, [-1]]
    t = y - Z[:, -1] * tot
    sol = np.linalg.lstsq(A, t, rcond=None)[0]
    return np.append(sol, tot - sol.sum())


def kernel_own(f, x, bg, m, rng, paired=True):
    """KernelSHAP with m sampled coalitions (sizes drawn from the Shapley kernel, uniform subsets of that
    size), unit-weight least squares, efficiency constraint. paired=True adds the complement of each
    draw (Covert & Lee 2021): m/2 draws -> m coalitions. Rows used = m*K + K + 1."""
    d = len(x)
    v0 = f(bg).mean()
    fx = f(x[None])[0]
    sizes, p = _kernel_sizes(d)
    n_draw = m // 2 if paired else m
    s = rng.choice(sizes, size=n_draw, p=p)
    ranks = np.argsort(rng.random((n_draw, d)), axis=1).argsort(axis=1)
    Z = ranks < s[:, None]
    if paired:
        Z = np.vstack([Z, ~Z])
    y = coalition_values(f, x, bg, Z) - v0
    return _solve_constrained(Z.astype(float), y, v0, fx)


def permutation_own(f, x, bg, m, rng):
    """Permutation sampling with antithetic (reversed) permutations; m = total coalition evaluations
    (each permutation path of length d-1 inner coalitions, forward + reverse => 2(d-1) per permutation)."""
    d = len(x)
    v0 = f(bg).mean()
    fx = f(x[None])[0]
    n_perm = max(1, m // (2 * (d - 1)))
    phi = np.zeros(d)
    for _ in range(n_perm):
        perm = rng.permutation(d)
        for order in (perm, perm[::-1]):
            masks = np.zeros((d - 1, d), dtype=bool)
            for t in range(d - 1):
                masks[t:, order[t]] = True  # coalition after adding order[0..t]
            vals = np.concatenate([[v0], coalition_values(f, x, bg, masks), [fx]])
            phi[order] += np.diff(vals)
    return phi / (2 * n_perm)


def shap_lib(f, x, bg, m, seed, l1_reg="default"):
    """shap.KernelExplainer (library) with nsamples=m. l1_reg='default' keeps the library default."""
    import shap
    np.random.seed(seed)
    ex = shap.KernelExplainer(f, bg)
    kw = {} if l1_reg == "default" else {"l1_reg": l1_reg}
    return np.asarray(ex.shap_values(x[None], nsamples=m, silent=True, **kw)).reshape(-1)


def library_default_m(d):
    """nsamples='auto' of shap.KernelExplainer, capped at the number of proper coalitions."""
    m = 2 * d + 2048
    return min(m, 2 ** d - 2) if d <= 30 else m
