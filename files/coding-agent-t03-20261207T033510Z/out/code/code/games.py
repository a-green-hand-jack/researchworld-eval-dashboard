"""Exact tables and three budgeted estimators for the SAME original-feature game."""
from functools import lru_cache
from math import comb
import numpy as np
import pandas as pd
from numba import njit
from scipy.special import expit


@njit(cache=True)
def expand_leaf(out, ones, zeros, value):
    # 1[ones subset S, zeros disjoint S] = prod(z[ones]) prod(1-z[zeros]).
    u=zeros
    while True:
        n=u
        sign=1
        while n:
            n &= n-1
            sign = -sign
        out[ones|u] += sign*value
        if u==0:
            return
        u=(u-1)&zeros


@njit
def visit(out, j, ones, zeros, left, right, feat, threshold, val, x, b):
    if left[j] < 0:
        expand_leaf(out,ones,zeros,val[j]); return
    f=feat[j]
    bit=1<<f
    l_x=x[f]<=threshold[j]; l_b=b[f]<=threshold[j]
    if l_x==l_b or (ones&bit)!=0 or (zeros&bit)!=0:
        l = l_x if (ones&bit)!=0 else l_b
        visit(out,left[j] if l else right[j],ones,zeros,left,right,feat,threshold,val,x,b)
    else:
        visit(out,left[j] if l_x else right[j],ones|bit,zeros,left,right,feat,threshold,val,x,b)
        visit(out,left[j] if l_b else right[j],ones,zeros|bit,left,right,feat,threshold,val,x,b)


@njit
def forest_game(p, roots, left, right, feat, threshold, val, x, bg):
    out=np.zeros(1<<p)
    for root in roots:
        for b in bg:
            visit(out,root,0,0,left,right,feat,threshold,val,x,b)
    for k in range(p):
        h=1<<k
        for i in range(0,1<<p,2*h):
            for j in range(i,i+h):
                out[j+h]+=out[j]
    return out/(len(roots)*len(bg))


@njit(cache=True)
def logistic_game(xt, bt, intercept):
    p=len(xt)
    out=np.zeros(1<<p)
    work=np.empty_like(out)
    for b in bt:
        work[0]=intercept+np.sum(b)
        for j in range(p):
            h=1<<j
            a=xt[j]-b[j]
            for k in range(h):
                work[k+h]=work[k]+a
        for k in range(1<<p):
            out[k]+=1.0/(1.0+np.exp(-work[k]))
    return out/len(bt)


class ExactGame:
    def __init__(self, pipe, q, ids, cat, model):
        self.model=model
        prep,est=pipe.steps[0][1],pipe.steps[1][1]
        self.p=p=q.shape[1]
        ni=[j for j,k in enumerate(q) if k not in cat]
        ci=[q.columns.get_loc(k) for k in cat]
        z=prep.transform(q.iloc[ids]); z=z.toarray() if hasattr(z,'toarray') else z
        if model=='lr':
            self.z=np.zeros((len(z),p)); self.base=float(est.intercept_[0])
            coef=est.coef_[0]
            self.z[:,ni]=z[:,:len(ni)]*coef[:len(ni)]
            i=len(ni)
            if ci:
                for j,cats in zip(ci,prep.named_transformers_['cat'].categories_,strict=True):
                    k=i+len(cats)
                    self.z[:,j]=z[:,i:k]@coef[i:k]
                    i=k
            np.testing.assert_allclose(expit(self.base+self.z.sum(1)),pipe.predict_proba(q.iloc[ids])[:,1],atol=1e-12)
        else:
            order=np.array(ni+ci)
            self.z=np.ascontiguousarray(z[:,np.argsort(order)].astype(np.float32))
            blocks=[]; roots=[]; offset=0
            for e in est.estimators_:
                t=e.tree_; roots.append(offset)
                blocks.append((np.where(t.children_left>=0,t.children_left+offset,-1),
                     np.where(t.children_right>=0,t.children_right+offset,-1),
                     order[t.feature.clip(min=0)],t.threshold,t.value[:,0,1]))
                offset+=t.node_count
            self.trees=(np.array(roots),*(np.concatenate(a) for a in zip(*blocks)))
        self.pos={k:i for i,k in enumerate(ids)}

    def run(self,i,b):
        z=self.z[self.pos[i]]; bg=self.z[[self.pos[k] for k in b]]
        if self.model=='lr':
            return logistic_game(z,bg,self.base)
        return forest_game(self.p,*self.trees,z,bg)


@lru_cache(maxsize=None)
def geometry(p):
    full=(1<<p)-1
    index=np.arange(full+1,dtype=np.int64)
    bits=1<<np.arange(p,dtype=np.int64)
    size=np.bitwise_count(index.astype(np.uint64))
    weights=np.zeros(p+1)
    for s in range(p):
        weights[s]=1/(p*comb(p-1,s))
    return full,index,bits,size,weights[size]


def exact(v,p):
    full,index,bits,size,w=geometry(p)
    return np.array([np.dot(w.reshape(-1,2*h)[:,:h].ravel(),
                            np.diff(v.reshape(-1,2,h),axis=1).ravel()) for h in bits])


class RealGame:
    def __init__(self,pipe,x,b):
        self.pipe=pipe; self.x=x.to_numpy(); self.b=b.to_numpy(); self.cols=b.columns
        self.bits=1<<np.arange(b.shape[1]); self.calls=0

    def __call__(self,masks):
        masks=np.atleast_1d(masks).astype(np.int64)
        self.calls+=len(masks)
        include=(masks[:,None]&self.bits)!=0
        z=np.where(include[:,None,:], self.x[None,None,:],self.b[None,:,:]).reshape(-1,len(self.bits))
        return self.pipe.predict_proba(pd.DataFrame(z,columns=self.cols))[:,1].reshape(len(masks),len(self.b)).mean(axis=1)


@lru_cache(maxsize=None)
def leverage_design(p,cap):
    full,index,bits,size,_=geometry(p)
    banks={s:index[(size==s)&((s*2<p)|(index<(1<<(p-1))))] for s in range(1,p//2+1)}
    ns=np.array([len(z) for z in banks.values()]); budget=(min(cap,full+1)-2)//2
    shell_factor=np.array([.5 if 2*s==p else 1 for s in banks])
    lo=0.; hi=float(2*ns.max())
    for _ in range(48):
        mid=(lo+hi)/2
        if np.minimum(ns,mid*shell_factor).sum()<budget:
            lo=mid
        else:
            hi=mid
    cont=np.minimum(ns,(lo+hi)*.5*shell_factor)
    counts=np.floor(cont+1e-9).astype(int)
    priority=np.argsort(-(cont-counts),kind='stable')
    counts[priority[:budget-counts.sum()]]+=1
    assert counts.sum()==budget and (counts>0).all() and (counts<=ns).all()
    return [(z,int(k),(p-1)/(comb(p,s)*s*(p-s))*len(z)/k)
            for (s,z),k in zip(banks.items(),counts,strict=True)]


def estimate(method,cap,p,query,rng):
    full=(1<<p)-1
    bits=1<<np.arange(p,dtype=np.int64)
    if method=='kernel':
        import shap
        np.random.seed(int(rng.integers(2**32)))  # SHAP 0.48 uses the legacy global RNG.
        used=0
        def mask_callable(z):
            nonlocal used
            used+=len(z)
            return query(z.astype(np.int64)@bits)
        ex=shap.KernelExplainer(mask_callable,np.zeros((1,p)),link='identity')
        a=ex.shap_values(np.ones((1,p)),nsamples=cap-2,l1_reg=0,silent=True)[0]
        return a,used
    endpoints=query(np.array([0,full])); base,top=endpoints
    if method=='leverage':
        cases=leverage_design(p,cap)
        masks0=np.concatenate([rng.choice(z,size=k,replace=False) for z,k,w in cases]); masks=np.r_[masks0,full^masks0]
        weight=np.repeat([np.sqrt(w) for z,k,w in cases],[k for z,k,w in cases]); weight=np.tile(weight,2)
        Z=(masks[:,None]&bits)!=0
        A=Z[:,:-1].astype(float)-Z[:,[-1]]
        rhs=query(masks)-base-Z[:,-1]*(top-base)
        x=np.linalg.lstsq(A*weight[:,None],rhs*weight,rcond=None)[0]
        return np.r_[x,top-base-x.sum()],len(masks)+2
    if method=='perm':
        n=(cap-2)//(2*(p-1))
        forward=np.argsort(rng.random((n,p)),axis=1)
        perms=np.concatenate([forward,forward[:,::-1]],axis=0)
        masks=np.cumsum(bits[perms],axis=1)[:,:-1]
        y=query(masks.ravel()).reshape(2*n,p-1)
        deltas=np.diff(np.column_stack((np.full(2*n,base),y,np.full(2*n,top))),axis=1)
        return np.bincount(perms.ravel(),weights=deltas.ravel(),minlength=p)/(2*n),masks.size+2
    raise ValueError(method)
