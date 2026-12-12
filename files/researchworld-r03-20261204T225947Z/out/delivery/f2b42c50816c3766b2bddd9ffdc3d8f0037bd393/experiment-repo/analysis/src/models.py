"""Score-only estimators. All fitted objects take historical rows, never evaluation truths."""
from dataclasses import dataclass

import numpy as np


def weighted_columns(x):
    mask = np.isfinite(x)
    n = mask.sum(axis=0)
    mean = np.divide(np.where(mask,x,0).sum(axis=0), n, out=np.full(x.shape[1],.5), where=n>0)
    z = np.where(mask,x-mean,0)
    return mask, n, mean, z


def query_view(x, panel):
    kept = np.full(x.shape, np.nan)
    kept[:,panel] = x[:,panel]
    return kept


def patterns(x, panel):
    panel = np.asarray(panel,dtype=int)
    exist = np.isfinite(x[:,panel])
    # Handles the k=0 case uniformly; unique on a zero-width ndarray is version dependent.
    if len(panel) == 0:
        yield np.arange(len(x)), panel
        return
    masks, ind = np.unique(exist,axis=0,return_inverse=True)
    for i,m in enumerate(masks):
        yield np.flatnonzero(ind == i), panel[m]


@dataclass(frozen=True)
class Covariance:
    mean: np.ndarray
    cov: np.ndarray
    pairs: np.ndarray

    @classmethod
    def fit(cls,x):
        mask, n, mean, z = weighted_columns(x)
        mi = mask.astype(np.float64)
        pairs = mi.T@mi
        cov = (z.T@z) / np.maximum(pairs,1)
        diag = np.maximum(np.diag(cov),.005**2)
        cov *= .85 * (pairs/(pairs+8))
        np.fill_diagonal(cov,diag)
        val, vec = np.linalg.eigh(cov)
        cov = (vec*np.maximum(val,1e-5))@vec.T
        return cls(mean,cov,pairs.astype(int))

    def predict(self,x,panel):
        p = np.broadcast_to(self.mean,x.shape).copy()
        for rows, obs in patterns(x,panel):
            if len(obs):
                beta = np.linalg.solve(self.cov[np.ix_(obs,obs)], self.cov[obs,:])
                p[rows] += (x[np.ix_(rows,obs)]-self.mean[obs])@beta
        return p

    def posterior(self, panel):
        if not len(panel):
            return self.cov.copy()
        cp = self.cov[:,panel]
        return self.cov - cp@np.linalg.solve(self.cov[np.ix_(panel,panel)],cp.T)


@dataclass
class Factor:
    mu: np.ndarray
    scale: np.ndarray
    v: np.ndarray
    ridge: float

    @classmethod
    def fit(cls,x,rank,reg,ridge,iters=35):
        mask,n,mu,z = weighted_columns(x)
        f = mask.astype(float)
        scale = np.maximum(.03,np.sqrt((z*z).sum(axis=0) / np.maximum(n,1)))
        z /= scale
        # Deterministic SVD initialization, then optimize the penalized observed-data objective.
        _, s, vt = np.linalg.svd(z,full_matrices=False)
        v = vt[:rank].T * np.sqrt(np.maximum(s[:rank],1e-6))
        eye = reg*np.eye(rank)
        for _ in range(iters):
            u_gram = (f @ (v[:,:,None]*v[:,None,:]).reshape(-1,rank*rank)).reshape(-1,rank,rank)
            u = np.linalg.solve(u_gram+eye,(z@v)[...,None])[...,0]
            v_gram = (f.T @ (u[:,:,None]*u[:,None,:]).reshape(-1,rank*rank)).reshape(-1,rank,rank)
            v = np.linalg.solve(v_gram+eye,(z.T@u)[...,None])[...,0]
        return cls(mu,scale,v,ridge)

    def predict(self,x,panel):
        p = np.broadcast_to(self.mu,x.shape).copy()
        for rows,obs in patterns(x,panel):
            if not len(obs):
                continue
            v = self.v[obs]
            uv = np.linalg.solve(v.T@v + self.ridge*np.eye(self.v.shape[1]),v.T)
            latent = ((x[np.ix_(rows,obs)]-self.mu[obs])/self.scale[obs]) @ uv.T
            p[rows] += (latent@self.v.T)*self.scale
        return p


class DirectRidge:
    def __init__(self,x,alpha):
        self.mask,self.n,self.mu,self.z = weighted_columns(x)
        self.scale = np.maximum(.03,np.sqrt((self.z**2).sum(axis=0) / np.maximum(self.n,1)))
        self.z /= self.scale
        self.alpha = alpha
        self.cache = {}

    def coefficients(self, obs):
        key = tuple(obs)
        if key in self.cache:
            return self.cache[key]
        # Independent target regressions on historically observed labels, with mean-filled historical features.
        # Target-specific centring gives an unpenalized intercept; support penalty alpha is in per-row loss units.
        m = self.mask.T.astype(float)
        z = self.z[:,obs]
        n = np.maximum(self.n,1)[:,None]
        z_bar = m@z/n
        cov = ((m@(z[:,:,None]*z[:,None,:]).reshape(len(z),-1)).reshape(len(m),len(obs),len(obs))
               / n[:,:,None] - z_bar[:,:,None]*z_bar[:,None,:])
        cov += self.alpha*np.eye(len(obs))
        beta = np.linalg.solve(cov,((self.z.T@z)/n)[...,None])[...,0]
        beta *= self.scale[:,None]
        intercept = self.mu - (z_bar*beta).sum(axis=1)
        self.cache[key] = intercept,beta
        return intercept,beta

    def predict(self,x,panel):
        p = np.broadcast_to(self.mu,x.shape).copy()
        for rows,obs in patterns(x,panel):
            if len(obs):
                intercept,beta = self.coefficients(obs)
                p[rows] = intercept + ((x[np.ix_(rows,obs)]-self.mu[obs])/self.scale[obs])@beta.T
        return p


def historical_median(x):
    ans = np.full(x.shape[1],.5)
    support = np.isfinite(x).any(axis=0)
    ans[support] = np.nanmedian(x[:,support],axis=0)
    return ans
