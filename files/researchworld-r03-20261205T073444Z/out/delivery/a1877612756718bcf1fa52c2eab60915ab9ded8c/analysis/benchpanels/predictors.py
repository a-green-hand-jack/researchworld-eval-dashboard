"""Inductive observed-entry factor and dense nonlinear score-only baselines."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from .model import subset_groups, predict_affine, fit_moments, POOL_PRIOR
from .splits import group_folds, rng_for


@dataclass
class Factor:
    mu: np.ndarray
    scale: np.ndarray
    loadings: np.ndarray
    penalty: float
    iterations: int
    converged: bool


def ridge_batch(z, mask, factors, penalty):
    rank = factors.shape[1]
    grams = mask @ (factors[:, :, None]*factors[:, None, :]).reshape(len(factors), rank**2)
    A = grams.reshape(len(z),rank,rank)+penalty*np.eye(rank)[None,:,:]
    return np.linalg.solve(A, (z@factors)[:,:,None]).squeeze(2)


def fit_factor(x, rank, penalty, max_iter=100, tol=1e-5):
    """Ridge ALS minimizes masked standardized squared error plus two ridge penalties."""
    mu = np.nanmean(x, axis=0)
    std = np.maximum(np.nanstd(x, axis=0), .5)
    mask = np.isfinite(x).astype(float)
    Z = np.where(mask, (x-mu)/std, 0.)
    _, s, v = np.linalg.svd(Z, full_matrices=False)
    V = v[:rank].T*np.sqrt(s[:rank]).clip(.1)
    prev = np.inf
    converged = False
    for i in range(max_iter):
        U = ridge_batch(Z, mask, V, penalty)
        V = ridge_batch(Z.T, mask.T, U, penalty)
        obj = np.sum((Z-mask*(U@V.T))**2) + penalty*(np.sum(U**2)+np.sum(V**2))
        if abs(obj-prev) <= tol*max(1.,obj):
            converged = True
            break
        prev = obj
    return Factor(mu,std,V,penalty,i+1,converged)


def predict_factor(fit, x, panel, T, blocks=None):
    pred = np.empty((len(x),len(T)))
    for ii,A in subset_groups(x,panel) if blocks is None else blocks:
        W = fit.loadings[list(A),:]
        z = (x[np.ix_(ii,A)]-fit.mu[list(A)])/fit.scale[list(A)]
        u = np.linalg.solve(W.T@W+fit.penalty*np.eye(W.shape[1]), W.T@z.T).T
        pred[ii] = fit.mu[list(T)] + (u@fit.loadings[list(T)].T)*fit.scale[list(T)]
    return pred


class Trees:
    """A learned scorer per obtained panel; all nonprobes are training targets."""
    def __init__(self, x, params, seed):
        if not np.isfinite(x).all():
            raise ValueError('Dense nonlinear comparator requires complete historical rows')
        self.x, self.params, self.seed = x, params, seed
        self.cache = {}

    def predict(self, x, panel, T):
        S = tuple(sorted(panel))
        if not S:
            return np.broadcast_to(self.x[:,T].mean(axis=0), (len(x),len(T))).copy()
        if S not in self.cache:
            R = [j for j in range(self.x.shape[1]) if j not in S]
            m = ExtraTreesRegressor(n_estimators=100, max_features=self.params[0], min_samples_leaf=self.params[1],
                                    random_state=self.seed, n_jobs=1)
            y = self.x[:,R[0]] if len(R) == 1 else self.x[:,R]
            self.cache[S] = (R,m.fit(self.x[:,S],y))
        R,m = self.cache[S]
        pred = m.predict(x[:,S]).reshape(len(x),len(R))
        return pred[:,[R.index(t) for t in T]]


def tune_cases(train, target_blocks, bank, *key):
    n = train.shape[1]
    full = list(range(n))
    rng = rng_for('inner-panels', *key)
    panel_sizes = [1,2,3,5] if bank == 'open' else [1,3,8,16]
    # Sample fixed-target and complement cases. Targets are never in an acquired panel.
    for block in [None]+sorted(np.unique(target_blocks).tolist()):
        T = [] if block is None else np.flatnonzero(target_blocks == block).tolist()
        probes = [j for j in full if j not in T]
        for k in panel_sizes:
            if k > len(probes) or k == n:
                continue
            for order in (rng.permutation(probes), rng.permutation(probes)):
                S = tuple(sorted(map(int, order[:k])))
                yield S, tuple(T or [j for j in full if j not in S])


def losses(pred, Y, low, groups):
    """Sum over group macro units after per-row observed-target averaging."""
    e = np.abs(Y-np.minimum(np.maximum(low,pred),100.))
    n = np.isfinite(e).sum(axis=1)
    ok = n > 0
    if not np.any(ok):
        return 0.,0
    a = np.nansum(e,axis=1)[ok]/n[ok]
    _, inv = np.unique(groups[ok], return_inverse=True)
    mae = np.bincount(inv,weights=a)/np.bincount(inv)
    return float(mae.sum()),len(mae)


def tune(x, groups, target_blocks, lower, bank, nonlinear, *key):
    """Select rank/penalty and tree shape using inner group-disjoint predictions only."""
    fold = group_folds(groups, 2, *key)
    rank_grid = [1,2,3,5] if bank == 'open' else [1,2,4,8,12]
    factor_grid = [(r,lam) for r in rank_grid for lam in (.3,2.,8.)]
    tree_grid = [(feat,leaf) for feat in (.7,1.) for leaf in (2,10,30)] if nonlinear else []
    diagnostics = []
    for inner in (0,1):
        i,j = fold!=inner,fold==inner
        cols = np.flatnonzero(np.isfinite(x[i]).sum(axis=0) >= 3)
        A,Y = x[np.ix_(i,cols)],x[np.ix_(j,cols)]
        for kind, grid in [('factor',factor_grid),('trees',tree_grid)]:
            cases = list(tune_cases(A,target_blocks[cols],bank,*key,inner))
            for p in grid:
                if kind == 'factor':
                    f = fit_factor(A,*p)
                    pred = lambda S,T: predict_factor(f,Y,S,T)
                    convergence = (f.iterations, f.converged)
                else:
                    f = Trees(A,p,71)
                    pred = lambda S,T: f.predict(Y,S,T)
                    convergence = (None,None)
                L,N = 0.,0
                for S,T in cases:
                    add,cnt = losses(pred(S,T),Y[:,T],lower[cols][list(T)],groups[j])
                    L += add
                    N += cnt
                diagnostics.append(dict(kind=kind,param1=p[0],param2=p[1],inner_fold=inner,
                                        cases=len(cases),units=N,sum_loss=L,iterations=convergence[0],
                                        converged=convergence[1]))
    totals = {}
    for d in diagnostics:
        k = (d['kind'],d['param1'],d['param2'])
        a,b = totals.get(k,(0.,0))
        totals[k] = a+d['sum_loss'],b+d['units']
    def take(kind, rank1=False):
        subset = [(L/N,p,q) for (label,p,q),(L,N) in totals.items()
                  if label==kind and N and (not rank1 or p==1)]
        return min(subset)[1:]
    return take('factor',True),take('factor'),take('trees') if nonlinear else None,diagnostics
