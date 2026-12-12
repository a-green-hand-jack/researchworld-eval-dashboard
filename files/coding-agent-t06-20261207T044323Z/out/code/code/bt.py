"""Sum-loss ridge BT, known-response-shift calculus, and exact-refit diagnostics."""
import numpy as np
from scipy.special import expit
from scipy.linalg import solve


class BT:
    def __init__(self,p,ridge=1.,gtol=1e-10):
        self.p=p; self.m=len(p.roster); self.ridge=ridge; self.gtol=gtol
        pair,self.group,self.count=np.unique(p.a*self.m+p.b,return_inverse=True,return_counts=True)
        self.i,self.j=pair//self.m,pair%self.m
        self.X=(np.eye(self.m)[self.i]-np.eye(self.m)[self.j])
        self.sign=1-2*p.y
        self.s=np.bincount(p.a,p.y,minlength=self.m)-np.bincount(p.b,p.y,minlength=self.m)
        self.eye=np.eye(self.m)*ridge
        self.theta=self.fit(self.s)
        self.H=self.hessian(self.theta)
        self.Hi=solve(self.H,np.eye(self.m),assume_a='pos')

    def hessian(self,t):
        z=t[...,self.i]-t[...,self.j]
        w=expit(z)*expit(-z)*self.count
        h=np.zeros(z.shape[:-1]+(self.m,self.m))
        h[...,self.i,self.j]=-w
        h[...,self.j,self.i]=-w
        diag=np.arange(self.m)
        h[...,diag,diag]=-(h.sum(axis=-1))+self.ridge
        return h

    def gradient(self,t,s):
        p=expit(t[...,self.i]-t[...,self.j])*self.count
        return p@self.X+self.ridge*t-s

    def fit(self,s,start=None):
        """Vectorized damped Newton. Relative edge-logit step at most 1."""
        scalar=s.ndim==1
        s=np.atleast_2d(s)
        t=np.zeros(s.shape) if start is None else np.broadcast_to(start,s.shape).copy()
        for _ in range(120):
            g=self.gradient(t,s)
            active=np.max(np.abs(g),axis=1)>self.gtol
            if not np.any(active):
                assert np.isfinite(t).all()
                return t[0] if scalar else t
            h=self.hessian(t[active]); step=np.linalg.solve(h,g[active,:,None])[:,:,0]
            t[active] -= step/np.maximum(1,np.ptp(step,axis=1))[:,None]
        raise RuntimeError(f'Newton nonconvergence {self.p.name}: {np.max(np.abs(g)):.3g}')

    def deltas(self,ids):
        """Per-row change in score sufficient statistic, fixed schedule."""
        p=self.p
        signs=self.sign[ids]
        return (np.bincount(p.a[ids],signs,minlength=self.m)
                - np.bincount(p.b[ids],signs,minlength=self.m))

    def prefix_deltas(self,ids):
        return (self.X[self.group[ids]]*self.sign[ids,None]).cumsum(axis=0)

    def gap_drops(self,c,l):
        v=self.Hi[:,l]-self.Hi[:,c]
        return -self.sign*(v[self.p.a]-v[self.p.b])

    def certificate(self,leader,cap,slack):
        p=self.p
        l2=self.Hi.diagonal()
        levers=np.sqrt(l2[p.a]+l2[p.b]-2*self.Hi[p.a,p.b])
        L=levers.max()
        B=np.r_[0.,np.cumsum(np.sort(levers)[::-1][:cap])]
        valid=L*B<1
        rem=np.full(cap+1,np.inf)
        h=-np.log1p(-L*B[valid])
        rem[valid]=(np.expm1(h)-h)/L
        safe=np.full(cap+1,np.inf)
        for c in range(self.m):
            if c==leader:
                continue
            lin=np.r_[0.,np.cumsum(np.sort(np.maximum(0,self.gap_drops(c,leader)))[::-1][:cap])]
            norm=np.sqrt(l2[c]+l2[leader]-2*self.Hi[c,leader])
            safe=np.minimum(safe, self.theta[leader]-self.theta[c]-lin-norm*rem)
        ok=np.flatnonzero(safe>slack)
        return (int(ok[-1]) if len(ok) else -1),safe

    def witness(self,l,cap,rules,tol):
        p=self.p
        direct_winner=np.where(p.y==1,p.a,p.b)
        res={}
        order=np.argsort(-self.theta,kind='stable')
        for arm in rules:
            best=None
            for c in order:
                if l==c:
                    continue
                eligible=np.ones(len(p.a),dtype=bool)
                if arm=='direct':
                    eligible = (p.a==min(l,c))&(p.b==max(l,c))&(direct_winner==l)
                if arm=='incident':
                    eligible = (p.a==l)|(p.b==l)|(p.a==c)|(p.b==c)
                gain=self.gap_drops(c,l)
                if arm!='direct':
                    eligible &= gain>0
                ids=np.flatnonzero(eligible)
                if arm!='direct':
                    ids=ids[np.argsort(-gain[ids],kind='stable')]
                ids=ids[:min(cap,best['k']-1 if best is not None else cap)]
                if len(ids)==0:
                    continue
                ds=self.prefix_deltas(ids)
                for st in range(0,len(ds),32):
                    g=self.fit(self.s+ds[st:st+32],self.theta)
                    hit=np.flatnonzero(g[:,c]-g[:,l]>tol)
                    if len(hit):
                        i=int(hit[0]); k=st+i+1
                        # Replay the selected rows without the prefix-sum state.
                        check=self.fit(self.s+self.deltas(ids[:k]))
                        assert check[c]-check[l]>tol
                        best={'k':k,'challenger':p.roster[c],'reversed_gap':float(check[c]-check[l])}
                        break
            res[arm]=best
        return res


def iid_moments(v,k):
    """Moments of the sum of a uniformly chosen k-subset of a fixed vector."""
    n=len(v)
    return k*v.mean(), k*(1-k/n)*np.var(v, ddof=1)
