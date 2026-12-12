"""Score-only predictors and whole-task selectors; all inputs are historical.

Targets and budgets are external to these estimators. All stored scores are in
[0,1] after task-range normalization, before any calibration or model fitting.
"""
from dataclasses import dataclass
from itertools import combinations

import numpy as np


ALPHA = .10
JITTER = 1e-6  # in squared normalized-score units
INNER_K = 4
FACTOR_ALPHAS = [.035, .14, .56]
FACTOR_RANKS = [1, 2, 4, 8, 16]
COLD_RIDGES = [.002, .02, .2]
RIDGES = [.002, .02, .2, 2.]
OFFSETS = [0., .5, 2., 8.]


@dataclass
class Covariance:
    mean: np.ndarray
    cov: np.ndarray
    support: np.ndarray


def means(x):
    n = np.isfinite(x).sum(0)
    return np.divide(np.nansum(x, axis=0), n, out=np.full(x.shape[1], .5), where=n > 0)


def fit_cov(x, alpha=ALPHA):
    """PSD attenuated empirical covariance; diagonals equal marginal variances before jitter."""
    n = np.isfinite(x).sum(0)
    mu = means(x)
    z = np.nan_to_num(x-mu, nan=0.)/np.sqrt(np.maximum(n, 1))
    c = z.T @ z
    c = (1-alpha)*c + alpha*np.diag(c.diagonal()) + JITTER*np.eye(x.shape[1])
    return Covariance(mu, c, n)


def cond_state(fit, x, panel):
    """Common-score prediction and covariance by distinct *received* subsets.

    Only x[:,panel] is accessed for prediction. x may have arbitrary entries
    outside panel without changing either predictions or conditional moments.
    """
    panel = np.asarray(panel, dtype=int)
    if not len(panel):
        yield np.arange(len(x)), np.broadcast_to(fit.mean, x.shape), fit.cov
        return
    masks = np.isfinite(x[:,panel])
    unique, assignment = np.unique(masks, axis=0, return_inverse=True)
    for i, flags in enumerate(unique):
        rows = np.flatnonzero(assignment == i)
        s = panel[flags]
        c_s = fit.cov[s, :]
        if not len(s):
            yield rows, np.broadcast_to(fit.mean, (len(rows), x.shape[1])), fit.cov
        else:
            coeff = np.linalg.solve(fit.cov[np.ix_(s,s)], c_s)
            pred = fit.mean + (x[np.ix_(rows,s)]-fit.mean[s]) @ coeff
            c = fit.cov - c_s.T @ coeff
            yield rows, pred, c


def predict(fit, x, panel):
    out = np.empty_like(x, dtype=float)
    for r, yhat, _ in cond_state(fit, x, panel):
        out[r] = yhat
    return out


def family_weights(groups):
    if not len(groups):
        raise ValueError('cannot weight empty group support')
    _, ix, counts = np.unique(groups, return_inverse=True, return_counts=True)
    return 1/(len(counts)*counts[ix])


def target_weights(mask, groups):
    n = mask.sum(1)
    ok = n > 0
    if not ok.any():
        return np.zeros(mask.shape[1])
    return np.einsum('it,i->t', mask[ok], family_weights(groups[ok])/n[ok])


def trace_gains(c, targets, candidates, w):
    cross = c[np.ix_(targets,candidates)]
    return (w @ (cross**2))/c.diagonal()[candidates]


def update(c, j):
    return c - np.outer(c[:,j], c[j,:])/c[j,j]


def pooled_panel(fit, candidates, targets, w, k, deploy=False):
    c = fit.cov.copy()
    path = []
    for _ in range(k):
        b = np.array([i for i in candidates if i not in path])
        t = np.array([i for i in targets if i not in path or not deploy])
        gain = trace_gains(c,t,b,w[t])
        j = int(b[np.argmax(gain)])
        c = update(c, j)
        path.append(j)
    return path


def pooled_exact(fit, candidates, targets, w, budget, deploy=False):
    best, best_value = None, np.inf
    for subset in combinations(candidates, budget):
        s = list(subset)
        t = [j for j in targets if j not in s or not deploy]
        c = fit.cov[np.ix_(t,t)]
        if len(s):
            cov_ts = fit.cov[np.ix_(t,s)]
            c = c - cov_ts @ np.linalg.solve(fit.cov[np.ix_(s,s)], cov_ts.T)
        v = float(w[t] @ c.diagonal())
        if v < best_value:
            best, best_value = s, v
    return best, best_value


@dataclass
class Validation:
    fit: Covariance
    x: np.ndarray
    weights: np.ndarray  # weights across all inner folds, not normalized within fold


def validation_step(blocks, panel, targets, candidates, deploy=False):
    """Rank-one replay loss for each possible next score, exactly pre-clip.

    A missing attempted probe has d=0. In deployment, the candidate's cell
    (when observed) leaves the row's loss denominator and its post-reveal
    residual in the numerator is already zero. Rows are chosen upstream so all
    candidates retain >=1 target. All candidates use the *same* row weights.
    """
    total = np.zeros(len(candidates))
    t = np.array([i for i in targets if i not in panel or not deploy])
    for block in blocks:
        x, w = block.x, block.weights
        for rows, pred, c in cond_state(block.fit, x, panel):
            z = x[rows]
            r = np.nan_to_num(z-pred, nan=0.)
            e, d = r[:,t], r[:,candidates]
            obs = np.isfinite(z[:,t])
            b = c[np.ix_(t,candidates)]/c.diagonal()[candidates]
            gain = 2*d*(e @ b) - d**2*(obs @ (b**2))
            sse = (e**2).sum(1, keepdims=True) - gain
            denom = obs.sum(1, keepdims=True)
            if deploy:
                denom = denom - np.isfinite(z[:,candidates])
            if np.any(denom <= 0):
                raise ValueError('undefined calibration loss: no remaining target')
            total += w[rows] @ (sse/denom)
    return total


def val_panel(blocks, candidates, targets, k, deploy=False):
    path, log = [], []
    for _ in range(k):
        avail = [i for i in candidates if i not in path]
        risk = validation_step(blocks, path, targets, avail, deploy)
        i = int(np.argmin(risk))
        path.append(avail[i])
        log.append(dict(candidate=avail, preclip_mse=risk.tolist()))
    return path, log


def val_risk(blocks, panel, targets, deploy=False):
    t = [i for i in targets if i not in panel or not deploy]
    total = 0.
    for block in blocks:
        x = block.x
        resid = (x - predict(block.fit, x, panel))[:,t]
        total += block.weights @ np.nanmean(resid**2, axis=1)
    return float(total)


def val_exact(blocks, candidates, targets, budget, deploy=False):
    best, value = None, np.inf
    for subset in combinations(candidates,budget):
        v = val_risk(blocks, subset, targets, deploy)
        if v < value:
            best, value = list(subset), v
    return best, value


@dataclass
class Factor:
    mean: np.ndarray
    v: np.ndarray
    iterations: int
    objective: float


def factor_solve(z, obs, v, ridge):
    # z has zeros at missing cells. Batched normal equations are convenient at
    # these ranks and avoid row-wise Python loops.
    gram = np.einsum('it,ta,tb->iab', obs, v, v, optimize=True)
    gram += ridge*np.eye(v.shape[1])
    return np.linalg.solve(gram, (z @ v)[...,None])[...,0]


def fit_factor(x, rank, lam, max_iter=100, tolerance=1e-6):
    """Masked regularized low-rank fit with fixed train-column intercepts.

    Minimize sum_obs (score - mu - U V')² + lam*(||U||²_F + ||V||²_F).
    Complete matrices have the exact rank-constrained spectral solution.
    Otherwise alternate exact least-squares blocks with SVD initialization.
    """
    mu = means(x)
    obs = np.isfinite(x).astype(float)
    z = np.nan_to_num(x-mu, nan=0.)
    lhs, s, rhs = np.linalg.svd(z, full_matrices=False)
    rank = min(rank, len(s))
    if np.all(obs):
        scale = np.sqrt(np.maximum(0., s[:rank]-lam))
        v = rhs[:rank].T * scale
        u = lhs[:,:rank] * scale
        obj = float(np.sum((z-u@v.T)**2) + lam*(np.sum(u**2)+np.sum(v**2)))
        return Factor(mu, v, 0, obj)
    v = rhs[:rank].T * np.sqrt(s[:rank])
    last = np.inf
    for it in range(1, max_iter+1):
        u = factor_solve(z, obs, v, lam)
        v = factor_solve(z.T, obs.T, u, lam)
        obj = float(np.sum((z-(u@v.T)*obs)**2) + lam*(np.sum(u**2)+np.sum(v**2)))
        if abs(last-obj) <= tolerance*max(1.,obj):
            break
        last = obj
    return Factor(mu,v,it,obj)


def factor_predict(fit, x, panel, ridge):
    if not len(panel):
        return np.broadcast_to(fit.mean, x.shape).copy()
    z = x[:,panel]-fit.mean[panel]
    u = factor_solve(np.nan_to_num(z, nan=0.), np.isfinite(z).astype(float), fit.v[panel], ridge)
    return fit.mean + u @ fit.v.T


def offset_predict(mu, x, panel, ridge):
    if not len(panel):
        return np.broadcast_to(mu, x.shape).copy()
    z = x[:,panel]-mu[panel]
    n = np.isfinite(z).sum(1)
    residual = np.divide(np.nansum(z, axis=1), n+ridge, out=np.zeros(len(x)), where=n+ridge > 0)
    return mu + residual[:,None]


def ridge_predict(history, x, panel, lam):
    """Target-specific direct ridge on archived rows with complete chosen inputs.

    Used only in the exact-query audit; all nonqueried scores remain hidden.
    """
    mu = means(history)
    out = np.broadcast_to(mu, x.shape).copy()
    if not len(panel):
        return out
    assert np.isfinite(x[:,panel]).all()
    complete = np.isfinite(history[:,panel]).all(1)
    for j in range(history.shape[1]):
        if j in panel:
            continue
        keep = complete & np.isfinite(history[:,j])
        if keep.sum() < 2:
            continue
        z = history[np.ix_(keep,panel)]
        a = z.mean(0)
        z -= a
        y = history[keep,j]
        coef = np.linalg.solve(z.T@z + lam*np.eye(len(panel)), z.T@(y-y.mean()))
        out[:,j] = y.mean() + (x[:,panel]-a) @ coef
    return out


def theory_check(fit, x, panel, targets, probe):
    """Gain decompositions by held-out row; matches direct recomputation on finite cells."""
    before = predict(fit, x, panel)
    after = predict(fit, x, [*panel, probe])
    observed = np.isfinite(x[:,targets])
    n = observed.sum(1)
    shape = len(x)
    mod, val, identity, err = (np.full(shape, np.nan) for _ in range(4))
    for rows, p, c in cond_state(fit, x, panel):
        r = rows[(n[rows]>0) & np.isfinite(x[rows,probe])]
        if not len(r):
            continue
        c_cross = c[targets,probe]
        s = c[probe,probe]
        b = c_cross/s
        d = x[r,probe] - before[r,probe]
        e = x[np.ix_(r,targets)] - before[np.ix_(r,targets)]
        f = x[np.ix_(r,targets)] - after[np.ix_(r,targets)]
        mod[r] = (observed[r] @ (c_cross**2/s))/n[r]
        val[r] = np.nanmean(e**2-f**2, axis=1)
        identity[r] = np.nanmean(2*d[:,None]*e*b-d[:,None]**2*b**2, axis=1)
        err[r] = np.nanmax(np.abs(f - (e - d[:,None]*b)), axis=1)
    return mod, val, identity, err
