"""Per-request same-draw decision scores; no statistical guarantee claimed."""
import numpy as np
from scipy.stats import norm
from game import signed_top
FLOOR=1e-12

def scores(pairs):
    P,d=pairs.shape; v=pairs.mean(axis=0); order=np.lexsort((np.arange(d),-abs(v))); selected=order[:3]; others=order[3:]
    a=np.abs(v[order]); margin=min((a[2]-a[3])/2,a[2]); se=pairs.std(axis=0,ddof=1)/np.sqrt(P)
    contrasts=[]
    for i in selected:
        z=np.sign(v[i])*pairs[:,i];contrasts.append(z)
        for j in others:
            contrasts.extend((z+pairs[:,j],z-pairs[:,j]))
    c=np.array(contrasts); cs=c.mean(axis=1)/np.maximum(c.std(axis=1,ddof=1)/np.sqrt(P),FLOOR)
    half=(signed_top(pairs[:P//2].mean(axis=0))==signed_top(v)==signed_top(pairs[P//2:].mean(axis=0)))
    directional=np.sign(v[selected])*v[selected]/np.maximum(se[selected],FLOOR)
    return {'split':half,'margin':float(margin),'maxse':float(margin/max(se.max(),FLOOR)),'contrast':float(cs.min()),'directional':float(directional.min())}

def membership_verifier(pairs,alpha=.1):
    """Shared pair-draw adaptation of Goldwasser-Hooker top-k set test.
    Fixed candidate; marginal variances ignore pairwise covariance. Floors avoid
    published code's NaN-reject behavior. Selection/truncation approximation.
    """
    P,d=pairs.shape; v=pairs.mean(axis=0); order=np.lexsort((np.arange(d),-abs(v))); a=abs(v[order]); var=np.maximum(pairs.var(axis=0,ddof=1)/P,FLOOR**2)[order]
    for i in range(2,-1,-1):
        means=np.r_[a[i],a[3:]]; vs=np.r_[var[i],var[3:]]
        x1=means[0];xj=means[1:];s1=vs[0];sj=vs[1:];mu=(x1*sj+xj*s1)/(s1+sj);sd=np.sqrt(s1*s1/(s1+sj))
        num=norm.logsf((x1-mu)/sd);denom=np.full(len(xj),np.log(.5));mask=(np.arange(1,len(means))>=2)&(means[1]>mu)
        denom[mask]=norm.logsf((means[1]-mu[mask])/sd[mask]);logp=num-denom
        if np.any(~np.isfinite(logp)) or np.any(logp>=np.log(alpha)):return False
    return True
