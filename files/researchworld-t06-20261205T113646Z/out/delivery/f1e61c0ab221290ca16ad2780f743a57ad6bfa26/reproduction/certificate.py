"""Finite-edit pooled sign certifier: counted linear support and interval inclusion."""
from time import perf_counter

import numpy as np
from scipy.special import expit
from intervals import I, exact, down, up, center, dot_error, sigmoid, sigprime, remainder, inv_enclosure, rangedot


class Prefix:
    """For each coefficient row, exact-r support (upper-rounded), inventory-weighted."""
    def __init__(self,c,cap):
        c=np.atleast_2d(c)
        idx=np.argsort(-c,axis=1,kind='stable')
        k=cap[idx]
        self.values=np.take_along_axis(c,idx,axis=1)
        self.counts=np.cumsum(k,axis=1)
        self.total=int(cap.sum())
        tmp=self.values*k
        self.sums=np.column_stack((np.zeros(len(c)),np.cumsum(tmp,axis=1)))
        mag_abs=np.column_stack((np.zeros(len(c)),np.cumsum(np.abs(tmp),axis=1)))
        self.err=dot_error(mag_abs,np.arange(self.sums.shape[1]))
        self.good=(k*(self.values>0)).sum(axis=1)
        self.n=len(c)
        self.rows=np.arange(self.n)

    def index(self,k):
        k=np.broadcast_to(k,(self.n,))
        lo=np.zeros(self.n,dtype=int)
        hi=np.full(self.n,self.counts.shape[1],dtype=int)
        while np.any(lo<hi):
            mid=(lo+hi)//2
            before=(lo<hi)&(self.counts[self.rows,np.minimum(mid,self.counts.shape[1]-1)]<=k)
            hi=np.where(before,hi,mid)
            lo=np.where(before,mid+1,lo)
        return lo

    def coeff(self,k):
        if self.counts.shape[1]==0:
            return np.zeros(self.n)
        idx=self.index(k)
        return np.where(idx==self.counts.shape[1],0.,self.values[self.rows,np.minimum(idx,self.counts.shape[1]-1)])

    def support(self,k,at_most=True):
        if self.total==0:
            return np.zeros(self.n)
        k=np.broadcast_to(k,(self.n,))
        if at_most: k=np.minimum(k,self.good)
        k=np.minimum(k,self.total)
        idx=self.index(k)
        last=self.counts[self.rows,np.maximum(idx-1,0)]
        used=np.where(idx==0,0,last)
        addition=self.values[self.rows,np.minimum(idx,self.counts.shape[1]-1)]*(k-used)
        val=self.sums[self.rows,idx]
        err=self.err[self.rows,idx]
        return up(up(val+err)+up(addition))


class Support:
    """Enclose signed top-k including optional exact incident-count band."""
    def __init__(self,coefs,tie,cap):
        self.cap=cap
        lo,hi=np.atleast_2d(coefs.lo),np.atleast_2d(coefs.hi)
        self.pos=np.where(tie,np.maximum(hi,-lo),hi)
        self.neg=np.where(tie,np.maximum(-lo,hi),-lo)
        self.a=Prefix(self.pos,cap)
        self.b=Prefix(self.neg,cap)
        self.split=None

    def partition(self,mask):
        if self.split is None:
            self.split=tuple((Prefix(v[:,mask],self.cap[mask]),Prefix(v[:,~mask],self.cap[~mask])) for v in (self.pos,self.neg))

    @staticmethod
    def joint(inc,rest,k,r0,r1):
        # Discrete concave function of r; locate largest nonnegative increment
        # by comparing the exact binary64 endpoint coefficients (not a float difference).
        lo=np.full(inc.n,r0,dtype=int); hi=np.full(inc.n,min(r1,inc.total,k),dtype=int)
        while np.any(lo<hi):
            mid=(lo+hi)//2
            better=(lo<hi)&(inc.coeff(mid)>=np.maximum(0.,rest.coeff(k-mid-1)))
            hi=np.where(better,hi,mid)
            lo=np.where(better,mid+1,lo)
        return up(inc.support(lo,False)+rest.support(k-lo))

    def bounds(self,k,band=None):
        if band is None:
            return I(-self.b.support(k),self.a.support(k))
        assert self.split is not None
        a,b=(self.joint(*s,k,*band) for s in self.split)
        return I(-b,a)


def scalar_capacity(coeff2,edits,mask):
    """Integer doubled q^Tδ grouped by cost (take worst tie option)."""
    costs=np.where(edits.tie,np.abs(coeff2),-coeff2)
    order=np.argsort(-costs,kind='stable')
    return costs,order[(costs[order]>0)&mask[order]]


def direct_path(edits,coeff2,mask):
    costs,idx=scalar_capacity(coeff2,edits,mask)
    limits=np.cumsum(edits.cap[idx])
    gain=np.cumsum(costs[idx]*edits.cap[idx])
    return costs,idx,np.r_[0,limits],np.r_[0,gain]


def direct_total(path,k):
    cost,idx,lim,gain=path
    k=min(k,int(lim[-1]))
    j=np.searchsorted(lim,k,side='right')-1
    return int(gain[j]+(k-lim[j])*cost[idx[j]]) if j<len(idx) else int(gain[-1])


def exact_min(path,target):
    """First k whose maximum score decline reaches target, or None."""
    cost,idx,lim,gain=path
    p=int(np.searchsorted(gain,target))
    if p>=len(gain): return None
    if p==0: return 0
    step=int(cost[idx[p-1]])
    return int(lim[p-1]+(target-gain[p-1]+step-1)//step)


def allocation(edits,coeff,k,mask,h2h=None):
    # Actual chosen direction per group + multiplicity; tie choices share cap.
    sense=np.where(edits.tie & (coeff>0),-1,1)
    harm=coeff*sense
    group=np.flatnonzero(mask&(harm<0))
    if h2h is None:
        group=group[np.argsort(harm[group],kind='stable')]
    else:
        group=group[np.lexsort((group,~h2h[group]))]
    chosen=np.minimum(edits.cap[group],np.maximum(0,k-np.r_[0,np.cumsum(edits.cap[group])[:-1]])) if len(group) else np.array([],dtype=int)
    alloc=np.zeros(len(edits.cap),dtype=int)
    alloc[group]=chosen*sense[group]
    return alloc


class Pooled:
    def __init__(self,sc,edits,fit,a,b):
        g,T,d,raw,merge=sc.pool(a,b)
        s2=(T.T@sc.s2).astype(int)
        start=(T.T@fit.x)/g.p
        f=g.fit(s2,start,check=False)
        self.sc,self.edits=sc,edits
        self.a,self.b=a,b
        self.g,self.T,self.d,self.raw,self.merge,self.s2,self.f=g,T,d,raw,merge,s2,f
        self.mu=sc.s2[a]-sc.s2[b]
        self.edq=edits.delta[:,a]-edits.delta[:,b]
        self.idx=T.argmax(axis=1)
        self.ii,self.jj=self.idx[edits.i],self.idx[edits.j]
        self.direction=np.where(edits.tie,.5,-edits.y)
        self.inc,self.h2h=edits.masks(a,b)
        self.prep_seconds=None

    def influence(self,x=None):
        g=self.g
        if x is None: x=self.f.x
        z=x[g.i]-x[g.j]
        u=np.linalg.solve(g.hessian(z),g.reduce(self.d*expit(z)*expit(-z)))
        return self.edq*.5-self.direction*(u[self.ii]-u[self.jj])

    def prepare(self,mask):
        clock=perf_counter()
        g,T,d,s2,f=self.g,self.T,self.d,self.s2,self.f
        A=g.A
        x=exact(f.x)
        z=x[g.i]-x[g.j]
        p,w=sigmoid(z),sigprime(z)
        nw=g.n*w
        diag=np.arange(g.m)
        h=np.zeros((g.m,g.m)); H=I(h.copy(),h.copy())
        H.lo[g.i,g.j]=H.lo[g.j,g.i]=-nw.hi
        H.hi[g.i,g.j]=H.hi[g.j,g.i]=-nw.lo
        dg=exact(np.abs(A).T)@nw+g.lam_iv*g.p
        H.lo[diag,diag]=dg.lo
        H.hi[diag,diag]=dg.hi
        m=np.linalg.inv(g.hessian(f.x[g.i]-f.x[g.j]))
        Hi,self.eta=inv_enclosure(H,m)
        self.inv=Hi
        if Hi is None: return None
        g0=exact(A.T)@(g.n*(p-.5))+g.lam_iv*(g.p*f.x)-.5*s2
        ah=Hi[g.i]-Hi[g.j]
        h=exact(A.T)@(d*w)
        u=h@Hi
        self.shift=-(ah@g0)
        self.gamma=.5*self.mu-exact(d)@(p-.5)+u@g0
        self.remcoef=g.n*(u[g.i]-u[g.j])-d
        # Pooled within-target edits have no graph displacement. Exact zeros also improve sorting.
        fl=self.ii[mask];fr=self.jj[mask]
        delta=self.direction[mask]
        cv=(ah[:,fl]-ah[:,fr])*delta
        cm=.5*self.edq[mask]-(u[fl]-u[fr])*delta
        h2h=(fl==fr)
        cv.lo[:,h2h]=cv.hi[:,h2h]=0.
        cm.lo[h2h]=cm.hi[h2h]=.5*self.edq[mask][h2h]
        self.t=Support(cv,self.edits.tie[mask],self.edits.cap[mask])
        self.margin=Support(cm,self.edits.tie[mask],self.edits.cap[mask])
        V=(ah[:,g.i]-ah[:,g.j])*g.n
        mid,rad=center(V)
        self.Vpos,self.Vneg,self.Vrad=np.maximum(mid,0),np.minimum(mid,0),rad
        self.V=mid
        self.z,self.p,self.w=z,p,w
        self.mask=mask
        self.prep_seconds=perf_counter()-clock
        return self

    def check(self,k,band=None,max_iter=8):
        start=perf_counter()
        diag=dict(k=int(k),band=band,eta=self.eta)
        if self.inv is None:
            return dict(diag,status='inverse_defect',seconds=perf_counter()-start)
        if band is not None:
            self.t.partition(self.inc[self.mask]); self.margin.partition(self.inc[self.mask])
        rhs=self.t.bounds(k,band)+self.shift
        linear=self.margin.bounds(k,band)[0]+self.gamma
        diag['linear_lb']=float(linear.lo)
        # Use a pragmatic starting enclosure and outward hull/inflate updates.
        mid,rad=center(rhs)
        wid=np.maximum(1e-10,rad)
        B=I(down(mid-1.04*wid),up(mid+1.04*wid))
        for it in range(max_iter):
            r=remainder(self.z,self.p,self.w,B)
            C=rhs-rangedot(self.Vpos,self.Vneg,self.Vrad,r)
            violation=float(max(np.max(B.lo-C.lo),np.max(C.hi-B.hi)))
            if violation<=0:
                rmag=(self.remcoef*r).sum()
                lb=float((linear+rmag).lo)
                return dict(diag,status='certified' if lb>0 else 'sign_margin',verified_lb=lb,rem_lo=float(rmag.lo),
                            rem_hi=float(rmag.hi),iterations=it+1,max_displacement=float(B.absmax().max()),
                            inclusion_violation=violation,seconds=perf_counter()-start)
            lo,hi=np.minimum(B.lo,C.lo),np.maximum(B.hi,C.hi)
            widen=.08*(hi-lo)+1e-10
            B=I(down(lo-widen),up(hi+widen))
            if B.absmax().max()>32.: break
        return dict(diag,status='box_inclusion',iterations=it+1,max_displacement=float(B.absmax().max()),
                    inclusion_violation=violation,seconds=perf_counter()-start)

    def ordinary_check(self,k,max_iter=8):
        """Ordinary float diagnostic, not used for verified thresholds."""
        start=perf_counter()
        if self.inv is None: return dict(k=k,status='unavailable',seconds=perf_counter()-start)
        z=self.g.A@self.f.x
        p=expit(z); w=p*expit(-z)
        coef=self.influence()[self.mask]
        g=self.g
        Hinv=np.linalg.inv(g.hessian(z))
        ah=g.A@Hinv
        g0=g.reduce(g.n*(p-.5))+g.lam*g.p*self.f.x-.5*self.s2
        d=self.d
        u=(d*w)@ah
        cm=np.minimum(coef,np.where(self.edits.tie[self.mask],-coef,coef))
        cv=(ah[:,self.ii[self.mask]]-ah[:,self.jj[self.mask]])*self.direction[self.mask]
        cap=self.edits.cap[self.mask]
        eps=self.edits.tie[self.mask]
        Vp=np.maximum(self.V,0.); Vn=np.minimum(self.V,0.)
        post=Support(exact(cv),eps,cap).bounds(k)
        l=post.lo-ah@g0; h=post.hi-ah@g0
        mgn=.5*self.mu-d@(p-.5)+u@g0-Prefix(-cm,cap).support(k)[0]
        lo=l-.02*(h-l)-1e-10; hi=h+.02*(h-l)+1e-10
        a=g.n*(u[g.i]-u[g.j])-d
        for it in range(max_iter):
            re,rf=(expit(z+x)-p-w*x for x in (lo,hi))
            rl,rh=np.minimum(re,rf),np.maximum(re,rf)
            r0=(lo<=0)&(hi>=0)
            rc=(lo<=-2*z)&(hi>=-2*z)
            val=1-2*p+2*w*z
            rl=np.minimum(np.where(r0,np.minimum(rl,0.),rl),np.where(rc,val,np.inf))
            rh=np.maximum(np.where(r0,np.maximum(rh,0.),rh),np.where(rc,val,-np.inf))
            L=l-(Vp@rh+Vn@rl); U=h-(Vp@rl+Vn@rh)
            if np.all(lo<=L)&np.all(U<=hi):
                v=float(mgn+np.minimum(rl*a,rh*a).sum())
                return dict(k=k,status='numerical_positive' if v>0 else 'sign_margin',numeric_lb=v,seconds=perf_counter()-start)
            L=np.minimum(lo,L); U=np.maximum(hi,U); wdn=.08*(U-L)+1e-10
            lo=L-wdn; hi=U+wdn
            if np.max(np.maximum(np.abs(lo),np.abs(hi)))>32.: break
        return dict(k=k,status='box_inclusion',seconds=perf_counter()-start)