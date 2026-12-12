"""Exact minimum activated-task counts under a saturated, capped shift."""
import itertools
import math
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from boards import SCALE

RULES=('mean','median','min','borda')
CAPS=('a2','a5','a10','a20','h25','h50','ceiling','observed')


def cap(s, mode):
    if mode.startswith('a'):
        return np.minimum(s + int(mode[1:])*(SCALE//100), SCALE)
    if mode.startswith('h'):
        return s + (SCALE-s)*int(mode[1:])//100
    if mode=='ceiling':
        return np.full_like(s,SCALE)
    if mode=='observed':
        return np.broadcast_to(s.max(0),s.shape)
    raise ValueError(mode)


def others_max(s):
    """Largest rival score for every row; correct even with tied maxima."""
    i=int(s.argmax()); out=np.full_like(s,s[i]); out[i]=np.max(np.delete(s,i)); return out


def subsets(m,k=None):
    """Boolean masks in increasing cardinality (or one cardinality)."""
    return np.array([[(j in idx) for j in range(m)] for q in (range(m+1) if k is None else [k]) for idx in itertools.combinations(range(m),q)],dtype=np.int64)


def first_covered(cum, need, m):
    # cum excludes k=0; m+1 denotes unreachable.
    return np.where(need<=0,0,np.where(cum[:,-1]<need,m+1,1+(cum<need[:,None]).sum(1)))


class Engine:
    def __init__(self,s):
        self.s=s; self.n,self.m=s.shape; assert self.n>=2 and self.m>=1
        self.sorted=np.sort(s,axis=1)
        self.columns=np.sort(s,axis=0).T.copy()
        self.bcols=np.stack([np.searchsorted(c,x,'left')+np.searchsorted(c,x,'right')-1 for c,x in zip(self.columns,s.T)]).T
        self.b=self.bcols.sum(1)
        self.masks=subsets(self.m) if self.m<=8 else None
        self.hist={'bound':0,'infeasible':0,'enumerated':0,'milp':0}

    def bproblem(self,i,y,strict=1, gain=None):
        """Return per-task total gains a and relevant rival covering constraints."""
        x=self.s[i]
        # If the target moves up, the sorted original column includes a stale
        # self-win (2 points), not the usual self-tie (1 point).
        a=gain if gain is not None else np.array([np.searchsorted(c,v,'left')+np.searchsorted(c,v,'right')-1-int(v>u)-q for c,u,v,q in zip(self.columns,x,y,self.bcols[i])])
        rivals=np.arange(self.n)!=i
        high=self.b[rivals].max()
        j=np.flatnonzero(rivals & (self.b>=high-2*self.m))
        old=self.s[j]
        d=(old>x).astype(np.int64)+(old>=x)-(old>y)-(old>=y)
        return a,a[None,:]+d,self.b[j]-self.b[i]+strict

    def bcost(self,i,y,strict=1):
        a,c,r=self.bproblem(i,y,strict)
        m=self.m
        if (r<=0).all():
            self.hist['bound']+=1; return 0
        if (c.sum(1)<r).any():
            self.hist['infeasible']+=1; return m+1
        # Tight necessary bound from the most difficult individual rival.
        lb=int((np.cumsum(np.sort(c,axis=1)[:,::-1],axis=1)<r[:,None]).sum(1).max()+1)
        ords=np.argsort(-a,kind='stable')
        ub=int(np.flatnonzero((np.cumsum(c[:,ords],axis=1)>=r[:,None]).all(0))[0]+1)
        assert lb<=ub
        if lb==ub:
            self.hist['bound']+=1; return lb
        if self.masks is not None:
            self.hist['enumerated']+=1
            selected=(self.masks.sum(1)>=lb)&(self.masks.sum(1)<ub)
            z=self.masks[selected]
            ok=(z@c.T>=r).all(1)
            return int(z[np.flatnonzero(ok)[0]].sum()) if ok.any() else ub
        self.hist['milp']+=1
        # Covering integer program; exact zero relative gap, no time-limit fallback.
        constraints=LinearConstraint(c,r,np.full(len(r),np.inf))
        sol=milp(np.ones(m),integrality=np.ones(m),bounds=Bounds(0,1),constraints=constraints,
                 options={'mip_rel_gap':0.0})
        if sol.status!=0 or sol.x is None:
            raise RuntimeError(f'MILP failed ({i}): {sol.message}')
        v=np.rint(sol.x).astype('int64'); k=int(v.sum())
        assert np.max(np.abs(sol.x-v)) < 1e-5 and (c@v>=r).all() and lb<=k<=ub
        assert abs(sol.mip_dual_bound-k)<1e-5
        return k

    def cardinal(self,y,strict=1):
        s=self.s; m=self.m; x=y-s
        gap=others_max(s.sum(1))-s.sum(1)+strict
        out=[first_covered(np.cumsum(np.sort(x,axis=1)[:,::-1],axis=1),gap,m)]
        total=[np.where(out[0]<=m,np.maximum(gap,0),-1)]
        for k in [(m-1)//2,0]:
            threshold=(others_max(self.sorted[:,k])+strict)[:,None]
            missing=np.maximum(m-k-(s>=threshold).sum(1),0)
            reaches=(y>=threshold).sum(1)>=m-k
            out.append(np.where(reaches,missing,m+1)); assert (missing<=m).all()
            needs=np.maximum(threshold-s,0)
            affordable=(needs>0)&(y>=threshold)
            cheapest=np.sort(np.where(affordable,needs,2*SCALE),axis=1)
            total.append(np.where(reaches,np.where(np.arange(m)<missing[:,None],cheapest,0).sum(1),-1))
        return np.array(out).T,np.array(total).T

    def solve(self,y,strict=1):
        scores,lift=self.cardinal(y,strict)
        return np.column_stack([scores,[self.bcost(i,y[i],strict) for i in range(self.n)]]),lift

    def random_masks(self,y,z):
        """Board coverage on each mask; pair across rules and targets."""
        s=self.s; m=self.m
        z=z.astype('int64')
        seen=np.zeros((len(z),4),dtype=np.int64)
        mx=others_max(s.sum(1))
        order_thresholds=[others_max(self.sorted[:,k]) for k in [(m-1)//2,0]]
        for i in range(self.n):
            seen[:,0]+=s[i].sum()+z@(y[i]-s[i])>mx[i]
            for j,k in enumerate([(m-1)//2,0],1):
                threshold=order_thresholds[j-1][i]
                old=s[i]>threshold
                improve=(y[i]>threshold)&~old
                seen[:,j]+=old.sum()+z@improve.astype('int64')>=m-k
            _,c,r=self.bproblem(i,y[i])
            if (r<=0).all():
                seen[:,3]+=1
            elif (c.sum(1)>=r).all():
                active=r>0
                seen[:,3]+=(z@c[active].T>=r[active]).all(1)
        return seen

    def conventional_median(self,y):
        assert self.m%2==0 and self.masks is not None
        m=self.m; baseline=self.sorted[:,[m//2-1,m//2]].sum(1)
        rival=others_max(baseline)
        vals=np.where(self.masks[None,:,:],y[:,None,:],self.s[:,None,:]); vals.sort(axis=2)
        win=(vals[:,:,m//2-1]+vals[:,:,m//2])>rival[:,None]
        size=self.masks.sum(1)
        return np.min(np.where(win,size,m+1),axis=1)
