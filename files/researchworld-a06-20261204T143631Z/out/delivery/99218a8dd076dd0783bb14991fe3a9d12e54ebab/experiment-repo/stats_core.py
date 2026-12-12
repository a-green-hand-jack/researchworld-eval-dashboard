"""Finite-frame sampling, inference and allocation; probabilities in fractional units."""
from functools import lru_cache
import numpy as np
from scipy.stats import hypergeom, norm

ALPHA = .05
Z2 = norm.ppf(1-ALPHA/2)
Z1 = norm.ppf(1-ALPHA)


@lru_cache(maxsize=128)
def _steps(caps, quota):
    t = np.arange(min(quota),max(caps),dtype=np.int64)
    good = (t[None,:] >= np.array(quota)[:,None]) & (t[None,:] < np.array(caps)[:,None])
    h, k = np.nonzero(good)
    return h, 1/(t[k]*(t[k]+1))


def allocate(sd, w, caps, m, q=4):
    """Exact integer greedy Neyman. Each stratum's marginal gains decrease.

    Sorting independent increment priorities is equivalent to a greedy heap;
    lexicographic tie breaking takes the earlier stratum, then earlier increment.
    """
    caps = tuple(map(int,caps))
    quota = tuple(min(q,R) for R in caps)
    if not sum(quota) <= m <= sum(caps):
        raise ValueError(f'infeasible total {m} for quotas {quota} and caps {caps}')
    h, inv = _steps(caps,quota)
    gains = ((w*np.asarray(sd))**2)[h]*inv
    extra = m-sum(quota)
    if not extra:
        return np.asarray(quota)
    # argpartition finds the boundary without sorting the entire list. Choose
    # equal-to-boundary steps in fixed (stratum, step) order, not arbitrary order.
    pivot = np.partition(gains,len(gains)-extra)[len(gains)-extra]
    greater = np.flatnonzero(gains>pivot)
    tied = np.flatnonzero(gains==pivot)[:extra-len(greater)]
    chosen = np.concatenate([greater,tied])
    out = np.array(quota)+np.bincount(h[chosen],minlength=len(caps))
    assert out.sum() == m and np.all(out <= caps)
    return out


def shrink(variance, n):
    n = np.broadcast_to(n,np.shape(variance))
    pool = np.average(variance,weights=n-1)
    blend = n/(n+8)
    return np.sqrt(np.maximum(blend*variance+(1-blend)*pool,.025**2))


def feasible_budgets(R, frontier=(224,896,1792)):
    return tuple(m for m in frontier if m <= .60*np.sum(R) and m >= np.minimum(4,R).sum())


@lru_cache(maxsize=16384)
def _hypergeom_table(N,n,tail):
    """Integer total bounds for x=0..n by inversion of equal-tail tests."""
    if N == n:
        support = np.arange(n+1,dtype=np.int64)
        return support,support
    x = np.arange(n+1,dtype=np.int64)
    a,b = x.copy(),N-n+x
    while np.any(a<b):
        mid = (a+b)//2
        accept = hypergeom.sf(x-1,N,mid,n)>tail
        a = np.where(accept,a,mid+1)
        b = np.where(accept,mid,b)
    lo = a
    a,b = x.copy(),N-n+x
    while np.any(a<b):
        mid = (a+b+1)//2
        accept = hypergeom.cdf(x,N,mid,n)>tail
        a = np.where(accept,mid,a)
        b = np.where(accept,b,mid-1)
    return lo,a


def project_counts(c, sizes, populations, weights, tail, complement, direction):
    endpoints=[]
    for x,n,N in zip(c,sizes,populations):
        L,U = _hypergeom_table(int(N),int(n),tail)
        boundary = (L if direction=='lo' else U)[x]
        endpoints.append((boundary-x)/(N-n) if complement else boundary/N)
    return float(weights@np.asarray(endpoints))


def exact_interval(wins, losses, n, N, w, complement=False, candidates=1):
    """95% two-sided and distinct 95% lower. Without losses, binary accuracy."""
    count_types = 1 if losses is None else 2
    tail1 = ALPHA/(len(w)*count_types*candidates)

    def b(c,tail,side):
        return project_counts(c,n,N,w,tail,complement,side)

    wlo, whi, lower = b(wins,tail1/2,'lo'), b(wins,tail1/2,'hi'), b(wins,tail1,'lo')
    if losses is not None:
        wlo -= b(losses,tail1/2,'hi')
        whi -= b(losses,tail1/2,'lo')
        lower -= b(losses,tail1,'hi')
    return (wlo,whi,lower)


def normal_interval(est, variance, uplift, critical=(Z2,Z1), structural=False, census=False):
    if structural:
        return (0.,0.,0.)
    lo,hi = (-1.,1.) if uplift else (0.,1.)
    if census:
        return (est,est,est)
    if not variance > 0:
        return (lo,hi,lo)
    sd = np.sqrt(variance)
    q2,q1 = critical
    return max(lo,est-q2*sd),min(hi,est+q2*sd),max(lo,est-q1*sd)


def multiplier_crit(centered, coeff, normals):
    """Correlated Gaussian multiplier based on paired rows; columns with SE=0 omitted."""
    h,n,k = centered.shape
    flat = (centered*np.sqrt(coeff[:,None,None]/(n-1))).reshape((h*n,k))
    cov = flat.T@flat
    sd = np.sqrt(cov.diagonal())
    active = sd > 0
    if not active.any():
        return (Z2,Z1)
    ic = np.flatnonzero(active)
    corr = cov[np.ix_(ic,ic)]/np.outer(sd[active],sd[active])
    transform = np.linalg.cholesky(corr+np.eye(len(ic))*1e-12)
    gaussian = normals[:,:len(ic)]@transform.T
    # Conservative finite-simulation .95 quantile (ceil((B+1)*.95)th order).
    index = min(len(gaussian)-1,int(np.ceil((len(gaussian)+1)*.95))-1)
    return tuple(float(np.partition(x,index)[index]) for x in
                 (np.abs(gaussian).max(axis=1),gaussian.max(axis=1)))


def design_variance(stratum_var,m,R,w):
    return float((w*w*stratum_var)@(1/np.asarray(m)-1/np.asarray(R)))


def bbc_style(tune, rng, B=256):
    """Stratified row bootstrap-reselection and OOB estimate; not a lock CI."""
    H,n,k = tune.shape
    ij = rng.integers(0,n,size=(B,H,n))
    scores = tune[np.arange(H)[None,:,None],ij].sum(axis=(1,2))
    locks = scores.argmax(axis=1)
    count = np.zeros((B,H,n),dtype=np.int16)
    np.add.at(count,(np.arange(B)[:,None,None],np.arange(H)[None,:,None],ij),1)
    available = count==0
    oob_n = available.sum(axis=2)
    keep = (oob_n>0).all(axis=1)
    selected = tune.transpose(2,0,1)[locks[keep]]
    paired = selected-tune[None,:,:,0]
    oob_weight = available[keep]/oob_n[keep,:,None]
    return dict(oob_acc=float((selected*oob_weight).sum(axis=2).mean()) if keep.any() else None,
                oob_uplift=float((paired*oob_weight).sum(axis=2).mean()) if keep.any() else None,
                draws=B,successful=int(keep.sum()),skipped=int((~keep).sum()),
                mean_distinct=float((n-oob_n).sum(axis=1).mean()),
                mean_oob=float(oob_n.sum(axis=1).mean()))
