"""Shrinkage Gaussian score model, selectors, and comparison predictors."""
from itertools import combinations
import numpy as np
from scipy.linalg import solve
from scipy.spatial.distance import cdist


def solve_pd(a, b):
    return solve(a, b, assume_a='pos', check_finite=False)


def sym(x):
    return (x+x.T)*0.5


def fit_gaussian(x, shrink=.08, max_iter=80, tol=1e-5):
    """Regularized Gaussian EM over observed cells; max_iter=0 is mean fill."""
    mask = np.isfinite(x)
    x, mask = x[mask.any(axis=1)], mask[mask.any(axis=1)]
    if not mask.any(axis=0).all():
        raise ValueError('At least one task has no training labels')
    n, p = x.shape
    center, scale = np.nanmean(x, axis=0), np.maximum(np.nanstd(x, axis=0), 1e-4)
    z0 = (x-center)/scale
    z = np.where(mask, z0, 0.)
    eye = np.eye(p)
    # Mean-fill covariance divided by n, with the same diagonal shrinkage target.
    mu = z.mean(axis=0)
    cov = (1-shrink)*(z.T@z/n - np.outer(mu, mu)) + shrink*eye
    if mask.all() or max_iter == 0:
        return center+mu*scale, cov*np.outer(scale,scale), scale, 0, True
    pats, idx = np.unique(mask, axis=0, return_inverse=True)
    complete = mask.all(axis=1)
    solid = z[complete]
    s0, v0 = solid.T @ solid, solid.sum(axis=0)
    blocks = []
    for i, pat in enumerate(pats):
        missing = np.flatnonzero(~pat)
        if missing.size:
            obs = np.flatnonzero(pat)
            blocks.append((obs, missing, np.ix_(missing,missing), z[idx==i]))
    done = False
    for it in range(1,max_iter+1):
        sum_z, sum_zz = v0.copy(), s0.copy()
        for obs, mis, mm, block in blocks:
            a = solve_pd(cov[np.ix_(obs,obs)], cov[np.ix_(obs,mis)])
            ex = block.copy()
            ex[:,mis] = mu[mis]+(block[:,obs]-mu[obs])@a
            sum_z += ex.sum(axis=0)
            sum_zz += ex.T@ex
            sum_zz[mm] += len(block)*sym(cov[mm]-cov[np.ix_(mis,obs)]@a)
        new_mu = sum_z/n
        new_cov = (1-shrink)*sym(sum_zz/n-np.outer(new_mu,new_mu))+shrink*eye
        dev = max(np.abs(new_cov-cov).max(), np.abs(new_mu-mu).max())
        mu, cov = new_mu, new_cov
        if dev < tol:
            done = True
            break
    return center+mu*scale, cov*np.outer(scale,scale), scale, it, done


def rank_one(cov, scale):
    c = cov / np.outer(scale, scale)
    w, v = np.linalg.eigh(c)
    b = w[-1]*np.outer(v[:,-1], v[:,-1])
    np.fill_diagonal(b, np.diag(c))
    return b*np.outer(scale,scale)


def cond(cov, probes):
    """Return coefficient (observed x all tasks) and posterior variances."""
    s = np.asarray(probes, dtype=int)
    if not len(s):
        return np.empty((0,len(cov))), np.diag(cov).copy()
    a = solve_pd(cov[np.ix_(s,s)], cov[s,:])
    post = np.maximum(0, np.diag(cov)-np.sum(cov[:,s]*a.T,axis=1))
    post[s] = 0.
    return a, post


def greedy(cov, pool, targets, policy, k):
    """Sequential conditional covariance update. Targets already measured contribute zero."""
    pool = np.sort(pool); t = np.asarray(targets, dtype=int)
    c = cov.copy()
    s = []
    for _ in range(k):
        d = np.diag(c)
        gains = np.sum(c[np.ix_(t,pool)]**2,axis=0)/d[pool]
        if policy == 'transfer':
            gains -= d[pool]*np.isin(pool,t)
        elif policy == 'variance':
            gains = d[pool]
        elif policy != 'trace':
            raise ValueError(policy)
        p = pool[gains.argmax()]
        s.append(p)
        c -= np.outer(c[:,p],c[p,:])/d[p]
        c[p,:] = 0; c[:,p] = 0
        pool = pool[pool!=p]
    return np.asarray(s,dtype=int)


def exact(cov, pool, targets, ks):
    out = {}
    for k in ks:
        r, best = min((cond(cov,s)[1][targets].sum(), s) for s in combinations(pool,k))
        out[k] = np.asarray(best,dtype=int),r
    return out


def predict(mu, cov, y, probes):
    """y is evaluation rows; only attempted probe cells are ever passed to predictor."""
    probes = np.asarray(probes,dtype=int)
    seen = y[:,probes]
    pats, ids = np.unique(np.isfinite(seen),axis=0,return_inverse=True)
    pred = np.empty_like(y); var = np.empty_like(y)
    for i,pat in enumerate(pats):
        ix = ids==i
        s = probes[pat]
        a, v = cond(cov,s)
        pred[ix] = mu+(seen[ix][:,pat]-mu[s])@a
        var[ix] = v
    return pred,var


def knn(x, y, probes, scale, fallback, neighbors=15):
    """Available-overlap standardized distances, target-wise 15-neighbor average.

    Candidates must share at least half the successful probes for that test row.
    A smaller number of neighbors is allowed; no neighbors implies column mean.
    """
    pred = np.broadcast_to(fallback,y.shape).copy()
    p = np.asarray(probes,dtype=int)
    if not len(p):
        return pred
    xs, ys = x[:,p]/scale[p], y[:,p]/scale[p]
    n = len(x)
    if np.isfinite(xs).all() and np.isfinite(ys).all() and np.isfinite(x).all():
        m = min(neighbors,n)
        d = cdist(ys,xs,'sqeuclidean')
        ix = np.argpartition(d, m-1, axis=1)[:,:m]
        return x[ix].mean(axis=1)
    available = np.isfinite(x)
    for i, zi in enumerate(ys):
        k = np.isfinite(zi).sum()
        if not k:
            continue
        delta = xs-zi
        shared = np.isfinite(delta).sum(axis=1)
        d = np.divide(np.nansum(delta**2,axis=1),shared,out=np.full(n,np.inf),where=shared>0)
        d[shared*2<k] = np.inf
        idx = np.argsort(d,kind='stable')
        idx = idx[np.isfinite(d[idx])]
        if len(idx):
            good = available[idx]
            count = good.cumsum(axis=0)
            use = good & (count<=neighbors)
            m = use.sum(axis=0)
            pred[i] = np.divide(np.where(use,x[idx],0.).sum(axis=0),m,out=pred[i],where=m>0)
    return pred
