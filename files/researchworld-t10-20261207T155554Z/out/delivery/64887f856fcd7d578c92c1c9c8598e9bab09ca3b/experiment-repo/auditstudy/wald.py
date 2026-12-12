"""Finite-frame Wald controls with a single sampled-label variance source."""
import numpy as np
from numba import njit
from .hg import CROSSED, EMPTY_BIN, WALD_SINGULAR, WALD_FALLBACK

Z975 = 1.959963984540054


@njit(cache=True)
def sample_cov(a,b):
    return np.dot(a-a.mean(),b-b.mean())/(len(a)-1)


@njit(cache=True)
def shift(s,y,mu,var,mode):
    # mode 0: label-only; 1: fixed PPI; 2: known-frame denominator power tuning.
    n = len(y)
    if mode == 1:
        lam = 1.
        f = 0
    elif mode == 2 and n > 1 and var > 0:
        lam = sample_cov(y,s)/var
        f = 0
    else:
        lam = 0.
        f = WALD_SINGULAR if mode == 2 else 0
    residual = y-lam*s
    theta = residual.mean()+lam*mu
    return theta,residual,f


@njit(cache=True)
def fit_component(M,s,y,mu,var,mode):
    n = len(y)
    if n == 0:
        return np.nan,np.nan,EMPTY_BIN|WALD_SINGULAR
    if n == M:
        return y.mean(),0.,0
    theta,residual,f = shift(s,y,mu,var,mode)
    if n <= 1:
        return theta,np.nan,f|WALD_SINGULAR
    vv = sample_cov(residual,residual)
    return theta,(1.-n/M)*vv/n,f


@njit(cache=True)
def clip(M,n,x,theta,variance,f):
    if not np.isfinite(variance):
        return float(x),float(M-n+x),theta,f|WALD_FALLBACK
    rad = Z975*np.sqrt(variance)
    l = max(float(x),M*(theta-rad))
    u = min(float(M-n+x),M*(theta+rad))
    if l > u:
        return float(x),float(M-n+x),theta,f|CROSSED
    return l,u,theta,f


@njit(cache=True)
def wald(M,s,y,mu,var,mode):
    t,v,f = fit_component(M,s,y,mu,var,mode)
    return clip(M,len(y),int(y.sum()),t,v,f)


@njit(cache=True)
def strat(M0,M1,s,y,b,mu0,mu1,v0,v1,mode):
    t0,a,f = fit_component(M0,s[~b],y[~b],mu0,v0,mode)
    t1,c,g = fit_component(M1,s[b],y[b],mu1,v1,mode)
    M = M0+M1
    w0,w1 = M0/M,M1/M
    return clip(M,len(y),int(y.sum()),w0*t0+w1*t1,w0*w0*a+w1*w1*c,f|g)
