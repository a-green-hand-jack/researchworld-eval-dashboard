"""Score predictors and static whole-task panel selectors."""
import numpy as np
from scipy.linalg import solve

LAM = (.03,.15,.40,.70)
RANKS = (1,2,4,8)
NEIGHBORS = (5,15,40,100)

def moments(x):
    mask = np.isfinite(x).astype(float)
    count = mask.sum(axis=0)
    if min(count)<2:
        raise ValueError('at least two fits per column required')
    mu = np.nanmean(x,axis=0)
    sd = np.maximum(np.nanstd(x,axis=0),1e-6)
    z = np.where(mask,(x-mu)/sd,0.)
    n = mask.T@mask
    first = z.T@mask
    ss = (z*z).T@mask
    denom = np.maximum(n,1)
    pair_var = np.maximum(ss-first**2/denom,0)
    den = np.sqrt(pair_var*pair_var.T)
    p = np.divide(z.T@z-first*first.T/denom, den, out=np.zeros_like(n),where=(den>1e-10)&(n>=4))
    return mu,sd,np.clip((p+p.T)/2,-1,1),n

def base_corr(p,n,tau):
    p = p*n/(n+tau+1e-14)
    np.fill_diagonal(p,1.)
    vals, vecs = np.linalg.eigh(p)
    out = (vecs*np.maximum(vals,1e-6))@vecs.T
    s = np.sqrt(np.diag(out))
    return out/s[:,None]/s[None,:]

def shrink(r,sd,lam):
    return ((1-lam)*r+lam*np.eye(len(sd)))*sd[:,None]*sd[None,:]

def condition(c,s,t):
    if not len(s): return np.empty((0,len(t))),c[t,t].copy()
    v = c[np.ix_(s,t)]
    b = solve(c[np.ix_(s,s)],v,assume_a='pos',check_finite=False)
    return b,np.maximum(c[t,t]-np.sum(v*b,axis=0),0)

def choose(c,avail,t,k,method):
    """Return nested order; Schur updates work in the candidate/audit submatrix."""
    avail=np.asarray(avail,dtype=int); t=np.asarray(t,dtype=int)
    k=min(k,len(avail))
    if not k: return np.empty(0,dtype=int)
    ix=np.r_[avail,t]; g=c[np.ix_(ix,ix)].copy(); m=len(avail)
    v = np.diag(g)[:m]
    if method=='static':
        return avail[np.argsort(-np.sum(g[:m,m:]**2,axis=1)/v,kind='stable')[:k]]
    if method not in ('trace','entropy'): raise ValueError(method)
    sel=[]; used=np.zeros(m,dtype=bool)
    for i in range(k):
        v=np.maximum(np.diag(g)[:m],1e-20)
        merit=(g[:m,m:]**2).sum(axis=1)/v if method=='trace' else v
        j=np.argmax(np.where(used,-np.inf,merit)); sel.append(j); used[j]=True
        vj=g[:,j].copy(); g-=np.outer(vj,vj)/v[j]
    return avail[sel]

def factor_fit(x,mu,sd,r):
    r=min(r,x.shape[1]-1,x.shape[0]-1)
    z=(x-mu)/sd; obs=np.isfinite(z); imp=np.nan_to_num(z)
    for _ in range(30):
        u,a,v=np.linalg.svd(imp,full_matrices=False)
        low=(u[:,:r]*a[:r])@v[:r]
        imp=np.where(obs,z,low)
    return v[:r].T * np.sqrt(np.maximum(a[:r]**2/len(x),1e-6))[None,:]

def factor_predict(load,y,s,t,mu,sd):
    if not len(s): return np.broadcast_to(mu[t],(len(y),len(t)))
    u=load[s]; rhs=u.T@u+.2*np.eye(load.shape[1]); coef=solve(rhs,u.T@((y-mu[s])/sd[s]).T,assume_a='pos',check_finite=False)
    return mu[t]+(coef.T@load[t].T)*sd[t]

class Neighbors:
    def __init__(self,x,mu,sd):
        self.x=x; self.mu=mu; self.sd=sd
        self.z=(x-mu)/sd
        self.mask=np.isfinite(x)
    def predict(self,y,s,t,grid):
        preds=np.broadcast_to(self.mu[t],(len(grid),len(y),len(t))).copy()
        if not len(s): return preds
        z=self.z[:,s]; seen=np.isfinite(z); cnt=seen.sum(axis=1)
        for start in range(0,len(y),64):
            yq=(y[start:start+64]-self.mu[s])/self.sd[s]
            z0=np.nan_to_num(z)
            d=np.maximum((z0*z0).sum(axis=1)[None,:]+(yq*yq)@seen.T-2*yq@z0.T,0)/np.maximum(cnt,1)
            d+=1-cnt/len(s); d[:,cnt==0]=np.inf
            order=np.argsort(d,axis=1,kind='stable'); valid=np.isfinite(np.take_along_axis(d,order,axis=1))
            # Identical ranking for every audit task; each target skips unavailable labels.
            for j,task in enumerate(t):
                hit=self.mask[order,task]&valid
                suf=np.cumsum(hit,axis=1); values=self.x[order,task]
                for g,k in enumerate(grid):
                    use=hit&(suf<=k); n=use.sum(axis=1)
                    preds[g,start:start+len(yq),j]=np.divide(np.where(use,values,0).sum(axis=1),n,out=np.full(len(yq),self.mu[task]),where=n>0)
        return preds
