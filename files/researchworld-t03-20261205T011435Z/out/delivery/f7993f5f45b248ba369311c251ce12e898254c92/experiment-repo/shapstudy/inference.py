"""Case-weighted estimands, paired cluster intervals, and dedicated exact intervals."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.stats import beta

BOOT = 2000


def cp(k,n,alpha=.05):
    if n==0: return np.nan,np.nan
    if not 0<=k<=n: raise ValueError(f'binomial counts {k}/{n}')
    return (0. if k==0 else float(beta.ppf(alpha/2,k,n-k+1)),
            1. if k==n else float(beta.ppf(1-alpha/2,k+1,n-k)))


def ratio(num,den):
    num,den=np.broadcast_arrays(num,den)
    return np.divide(num,den,out=np.full(num.shape,np.nan),where=den>0)


@lru_cache(maxsize=40)
def _bootstrap(n):
    rng=np.random.default_rng(np.random.SeedSequence([8675309,n]))
    return rng.multinomial(n,np.full(n,1/n),size=BOOT).astype(float)


@dataclass
class Metric:
    # Each element is an equally weighted CASE (not an attempt).
    num: np.ndarray
    den: np.ndarray
    d_num: np.ndarray | None = None
    d_den: np.ndarray | None = None

    @classmethod
    def attempts(cls,num,den,*,rep=8):
        a=np.asarray(num,dtype=bool); b=np.asarray(den,dtype=bool)
        assert a.ndim==2 and a.shape==b.shape and not np.any(a & ~b)
        return cls(a.mean(axis=1),b.mean(axis=1),a[:,rep],b[:,rep])

    def point(self): return float(ratio(self.num.sum(),self.den.sum()))

    def exact(self,alpha=.05):
        if self.d_num is None or self.d_den is None: return np.nan,np.nan,np.nan,None,None
        k,n=int(self.d_num.sum()),int(self.d_den.sum())
        return float(ratio(k,n)),*cp(k,n,alpha),k,n

    def supported(self):
        return (np.count_nonzero(self.den)>19 and np.count_nonzero(self.num)>4
                and np.count_nonzero(self.den>self.num+1e-14)>4)


def percentiles(samples):
    if not np.isfinite(samples).all(): return None
    lo,hi=np.quantile(samples,[.025,.975])
    return None if hi-lo<=1e-14 else (float(lo),float(hi))


def interval(m, *, mean=False):
    point=m.point()
    if not np.isfinite(point): return point,np.nan,np.nan,'undefined'
    if m.supported() or mean:
        w=_bootstrap(len(m.num)); v=percentiles(ratio(w@m.num,w@m.den))
        if v is not None: return point,*v,'case_bootstrap'
    _,lo,hi,_,_=m.exact()
    return point,lo,hi,'dedicated_CP_fallback' if np.isfinite(lo) else 'insufficient_support'


def paired(a,b):
    """Point/CI for A minus B; paired case weights preserve both denominators."""
    if len(a.num)!=len(b.num): raise ValueError('contrast cases must align')
    p=a.point()-b.point()
    if not np.isfinite(p): return p,np.nan,np.nan,'undefined'
    if a.supported() and b.supported():
        w=_bootstrap(len(a.num)); bounds=percentiles(ratio(w@a.num,w@a.den)-ratio(w@b.num,w@b.den))
        if bounds is not None: return p,*bounds,'paired_case_bootstrap'
    _,l1,h1,_,_=a.exact(.025); _,l2,h2,_,_=b.exact(.025)
    if np.isfinite(l1) and np.isfinite(l2): return p,max(-1.,l1-h2),min(1.,h1-l2),'bonferroni_dedicated_CP_fallback'
    return p,np.nan,np.nan,'insufficient_support'


def decision(loss,limit):
    _,lo,hi,_,_=loss.exact()
    if not np.isfinite(hi): return 'undefined'
    if hi<=limit: return 'reliable'
    if lo>limit: return 'unreliable'
    return 'unresolved'


def selective_decision(cov,risk):
    _,lc,hc,_,_=cov.exact(); _,lr,hr,_,_=risk.exact()
    if lc>=.50 and hr<=.10: return 'demonstrated'
    if hc<.50 or lr>.10: return 'miss'
    return 'not_demonstrated'


def put(row,name,m, *, mean=False):
    p,lo,hi,kind=interval(m,mean=mean)
    d,dl,dh,k,n=m.exact()
    row.update({f'repeat_{name}_rate':p,f'repeat_{name}_lo':lo,f'repeat_{name}_hi':hi,f'repeat_{name}_ci':kind,
                f'dedicated_{name}_rate':d,f'dedicated_{name}_lo':dl,f'dedicated_{name}_hi':dh,
                f'dedicated_{name}_n':k,f'dedicated_{name}_den':n})
    return row


def put_delta(row,name,a,b):
    p,lo,hi,kind=paired(a,b)
    d=a.exact()[0]-b.exact()[0]
    row.update({f'delta_{name}':p,f'delta_{name}_lo':lo,f'delta_{name}_hi':hi,f'delta_{name}_ci':kind,
                f'dedicated_delta_{name}':d})
    return row
