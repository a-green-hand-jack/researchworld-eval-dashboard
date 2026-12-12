"""Compressed ridge Bradley–Terry fits and independently checked signs."""
from dataclasses import dataclass
from typing import NamedTuple
import numpy as np
from scipy.linalg import solve
from scipy.special import expit
from intervals import I, exact, up, down, sigmoid, upper_dot

class Fit(NamedTuple):
    x: np.ndarray
    iterations: int
    residual: float
    error: float


@dataclass
class Graph:
    m: int
    i: np.ndarray
    j: np.ndarray
    n: np.ndarray
    lam: float
    multiplicity: np.ndarray | None = None

    def __post_init__(self):
        self.p = np.ones(self.m) if self.multiplicity is None else np.asarray(self.multiplicity,dtype=float)
        self.diag = np.arange(self.m)
        self.A = np.eye(self.m)[self.i]-np.eye(self.m)[self.j]

    def reduce(self,v):
        return np.bincount(self.i,v,minlength=self.m)-np.bincount(self.j,v,minlength=self.m)

    def hessian(self,z):
        nw = self.n*expit(z)*expit(-z)
        h = np.zeros((self.m,self.m))
        h[self.i,self.j] = h[self.j,self.i] = -nw
        h[self.diag,self.diag] = self.lam*self.p+np.bincount(self.i,nw,minlength=self.m)+np.bincount(self.j,nw,minlength=self.m)
        return h

    def fit(self,s2,start=None,check=True):
        # s2 is twice the centered win totals (integer score numerators).
        s = .5*s2
        x = np.zeros(self.m) if start is None else np.array(start,copy=True)
        for step in range(60):
            z = x[self.i]-x[self.j]
            g = self.reduce(self.n*(expit(z)-.5))+self.lam*self.p*x-s
            residual = float(np.max(np.abs(g)))
            if residual < 3e-11:
                break
            h = self.hessian(z)
            dx = solve(h,g,assume_a='pos',check_finite=False)
            if np.max(np.abs(dx)) < 1.e-12:
                break
            zdx = dx[self.i]-dx[self.j]
            f = self.n@np.logaddexp(z*.5,-z*.5)+.5*self.lam*(self.p*x)@x-s@x
            for j in range(30):
                t = 2.**-j
                xn = x-t*dx
                zn = z-t*zdx
                if residual < 1e-6 or self.n@np.logaddexp(zn*.5,-zn*.5)+.5*self.lam*(self.p*xn)@xn-s@xn <= f+1e-12*max(1,abs(f)):
                    x=xn
                    break
            else:
                break
        return Fit(x,step+1,residual,self.gap_error(x,s2) if check else float('nan'))

    @property
    def lam_iv(self):
        # λ is the decimal mathematical value 0.01, 0.1 or 1.
        return I(down(self.lam),up(self.lam))

    def gradient_iv(self,x,s2):
        xi = exact(x)
        z = xi[self.i]-xi[self.j]
        return exact(self.A.T)@(self.n*(sigmoid(z)-.5))+self.lam_iv*(self.p*x)-.5*s2

    def gap_error(self,x,s2):
        g = self.gradient_iv(x,s2).absmax()
        # >= sqrt(2)*||g||_2 / lambda; ridge multiplicities >= 1.
        norm2 = upper_dot(g,g)
        return float(up(up(np.sqrt(up(2*norm2)))/self.lam_iv.lo))

    def gap_iv(self,fit,i,j):
        g = fit.x[i]-fit.x[j]
        return I(down(down(g)-fit.error),up(up(g)+fit.error))


class Schedule:
    def __init__(self,view,ridge=.1):
        self.view=view
        m=len(view.names)
        edges, eidx = np.unique(view.i*m+view.j,return_inverse=True)
        self.eidx = eidx
        self.group = eidx*3+view.y+1  # original canonical y=-1,0,1
        self.E = len(edges)
        self.counts = np.bincount(self.group,minlength=self.E*3).reshape(-1,3)
        self.graph = Graph(m,edges//m,edges%m,self.counts.sum(axis=1),ridge)
        self.s2 = self.compress(self.counts)
        self.weight = np.zeros((m,m),dtype=int)
        self.weight[self.graph.i,self.graph.j] = self.weight[self.graph.j,self.graph.i] = self.graph.n
        self.i,self.j = np.triu_indices(m,k=1)
        self.balance = self.symmetry(self.weight,self.i,self.j)

    @staticmethod
    def symmetry(weight,i,j):
        d = weight[i]-weight[j]
        d[np.arange(len(i)),i]=d[np.arange(len(i)),j]=0
        return np.all(d==0,axis=1)

    def compress(self,counts):
        return self.graph.reduce(counts[:,2]-counts[:,0]).astype(np.int64)

    def signs(self,fit,s2,weight=None):
        gap = self.graph.gap_iv(fit,self.i,self.j)
        out = np.full(len(self.i),2,dtype=np.int8)  # -1 / 0 algebraic tie / +1 / 2 unknown
        out[gap.lo>0] = 1
        out[gap.hi<0] = -1
        bal = self.balance if weight is None else self.symmetry(weight,self.i,self.j)
        out[bal] = np.sign(s2[self.i[bal]]-s2[self.j[bal]])
        return out

    def reweighted(self,counts):
        n = counts.sum(axis=1)
        g = Graph(self.graph.m,self.graph.i,self.graph.j,n,self.graph.lam)
        weight = np.zeros_like(self.weight)
        weight[g.i,g.j] = weight[g.j,g.i] = n
        return g,self.compress(counts),weight

    def pool(self,a,b):
        g = self.graph
        # a persists as merged node; map b to it.
        keep = np.delete(np.arange(g.m),b)
        idx = np.zeros(g.m,dtype=int)
        idx[keep] = np.arange(g.m-1)
        idx[b] = idx[a]
        merged = idx[a]
        T = np.eye(g.m-1)[idx]
        u,v = idx[g.i],idx[g.j]
        use = u!=v
        e = np.minimum(u[use],v[use])*(g.m-1)+np.maximum(u[use],v[use])
        edge,which = np.unique(e,return_inverse=True)
        i,j = edge//(g.m-1),edge%(g.m-1)
        n = np.zeros(len(i),dtype=int)
        np.add.at(n,which,g.n[use])
        d = self.weight[a]-self.weight[b]
        d[a]=d[b]=0
        pad = np.zeros(len(i),dtype=int)
        for e,(x,y) in enumerate(zip(i,j)):
            if x==merged:
                pad[e]=d[keep[y]]
            elif y==merged:
                pad[e]=-d[keep[x]]
        p = np.ones(g.m-1)
        p[merged]=2.
        h = Graph(g.m-1,i,j,n,g.lam,p)
        return h,T,pad,d,merged


class Edits:
    """One group per original edge/label. A mutable tie offers two choices but one shared cap."""
    def __init__(self,schedule,mutable=False):
        g = schedule.graph
        e,c = np.where(schedule.counts>0)
        keep = (c!=1)|mutable
        self.e,self.y = e[keep],c[keep]-1
        self.cap = schedule.counts[self.e,self.y+1]
        self.i,self.j = g.i[self.e],g.j[self.e]
        self.delta = (np.where(self.y==0,1,-2*self.y)[:,None]*g.A[self.e]).astype(int)
        self.tie = self.y==0
        self.s = schedule

    def masks(self,a,b):
        count = (self.i==a).astype(int)+(self.i==b)+(self.j==a)+(self.j==b)
        return count>0,count==2

    def serial(self,alloc):
        return [dict(a=self.s.view.names[self.i[t]],b=self.s.view.names[self.j[t]],
                     y=int(self.y[t]),edits=int(abs(alloc[t])), choice=int(np.sign(alloc[t])))
                for t in np.flatnonzero(alloc)]


def baseline(sc,fit):
    """Only guaranteed rank slots, even when baseline has near-ties."""
    signs = sc.signs(fit,sc.s2)
    strict = (signs==1)|(signs==-1)
    m = sc.graph.m
    ahead = np.bincount(np.where(signs[strict]>0,sc.i[strict],sc.j[strict]),minlength=m)
    behind = np.bincount(np.where(signs[strict]>0,sc.j[strict],sc.i[strict]),minlength=m)
    rank = np.where(behind+ahead==m-1,behind+1,0)
    out=[]
    for p,(i,j) in enumerate(zip(sc.i,sc.j)):
        a,b=(j,i) if signs[p]==-1 else (i,j)
        ra,rb=rank[a],rank[b]
        families=[]
        if ra>0 and rb==ra+1: families.append('adjacent')
        if ra==1 and strict[p]: families.append('leader')
        if families: families.append('union')
        if sc.view.name!='arena': families.append('all')
        g = sc.graph.gap_iv(fit,a,b)
        out.append(dict(pair=p,canonical_a=sc.view.names[i],canonical_b=sc.view.names[j],
                        a=sc.view.names[a],b=sc.view.names[b],i=int(a),j=int(b),
                        baseline_sign=int(signs[p]),sign_reason='integer' if sc.balance[p] else 'residual',
                        rank_a=int(ra) if ra else None,rank_b=int(rb) if rb else None,
                        baseline_margin=float(fit.x[a]-fit.x[b]),margin_bounds=[float(g.lo),float(g.hi)],
                        role=int(ra) if 'adjacent' in families and ra<=5 else None,
                        families=families))
    return out,rank
