"""Aggregated ridge Bradley–Terry and numerical guards."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve
from scipy.optimize import root
from scipy.special import expit


@dataclass(frozen=True)
class Fit:
    theta: np.ndarray
    hessian: np.ndarray
    residual: np.ndarray  # s - ∇F
    steps: int


class BT:
    def __init__(self, n_models, i, j, lam=1., weights=None):
        if lam <= 0:
            raise ValueError('A strictly positive ridge is required')
        self.m = n_models
        self.lam = float(lam)
        i, j = np.asarray(i,int), np.asarray(j,int)
        if i.size != j.size or (i>=j).any() or (i<0).any() or (j>=n_models).any():
            raise ValueError('Use canonically oriented valid distinct model indices')
        key, self.inverse = np.unique(i*n_models + j, return_inverse=True)
        self.i, self.j = np.divmod(key,n_models)
        self.weights = np.ones(len(i)) if weights is None else np.asarray(weights,float)
        self.n = np.bincount(self.inverse, weights=self.weights,minlength=len(key))
        if (self.weights<0).any() or not np.isfinite(self.weights).all():
            raise ValueError('Invalid counts')
        self.exposure = np.zeros((self.m,self.m),dtype=float)
        self.exposure[self.i,self.j] = self.exposure[self.j,self.i] = self.n
        self.eye = np.eye(self.m)
        # Explicit guard for arithmetic accumulation; solver residual is accounted separately.
        self.roundoff = 2e-11 + 16*np.finfo(float).eps*(1+self.n.sum())

    def divergence(self, e):
        return (np.bincount(self.i,e,minlength=self.m) - np.bincount(self.j,e,minlength=self.m))

    def outcome(self,y):
        w = np.bincount(self.inverse,self.weights*np.asarray(y)*.5,minlength=len(self.n))
        return self.divergence(w)

    def evaluate(self,t):
        d = t[self.i]-t[self.j]
        p = expit(d)
        w = self.n * p * expit(-d)
        gradient = self.divergence(self.n*p) + self.lam*t
        h = self.eye * self.lam
        h[self.i,self.j] = h[self.j,self.i] = -w
        h.flat[::self.m+1] += (np.bincount(self.i,w,minlength=self.m) +
                              np.bincount(self.j,w,minlength=self.m))
        return gradient,h

    def value_difference(self,t,step,s):
        z = t[self.i]-t[self.j]
        w = step[self.i]-step[self.j]
        # Stable loss difference for line search using log(1 + p*expm1(w)).
        if np.max(np.abs(w), initial=0.) < 20:
            pair = np.log1p(expit(z)*np.expm1(w))
        else:
            pair = np.logaddexp(0,z+w)-np.logaddexp(0,z)
        return float(self.n@pair + self.lam*((t+.5*step)@step) - s@step)

    def basis(self,tie):
        if tie is None:
            return self.eye
        u,v = sorted(tie)
        merge = self.eye[:,np.arange(self.m)!=v].copy()
        merge[v,u] = 1.
        return merge

    def fit(self,s,tie=None,initial=None):
        q = self.basis(tie)
        t = np.zeros(self.m) if initial is None else np.array(initial,dtype=float,copy=True)
        if tie is not None:
            u,v=tie
            t[u] = t[v] = (t[u]+t[v])/2
        t -= t.mean()
        for stepnum in range(65):
            g,h = self.evaluate(t)
            r = s-g
            projected = r if tie is None else q.T@r
            if np.linalg.norm(projected,np.inf) <= self.roundoff:
                return Fit(t,h,r,stepnum)
            # Preserve same lambda per original component under node merger.
            newt = solve(h,projected,assume_a='pos',check_finite=False) if tie is None else (
                q@solve(q.T@h@q,projected,assume_a='pos',check_finite=False))
            descent = float(r@newt)
            alpha = 1.
            while (alpha > 2**-30 and descent > 1e-15 and
                   self.value_difference(t,alpha*newt,s) > -1e-4*alpha*descent +
                   5*np.finfo(float).eps*float(np.linalg.norm(s,1))*max(1.,np.max(abs(t)))):
                alpha *= .5
            if alpha <= 2**-30:
                raise RuntimeError('BT line search failed')
            t += alpha*newt
            t -= t.mean()
        raise RuntimeError(f'BT fit did not converge; projected infinity residual {abs(projected).max()}')

    def fit_independent(self,s,tie=None,initial=None):
        """Independent row-level score equations on dyads, without the Newton fit/evaluate path."""
        q = self.basis(tie)
        pairs = q[self.i] - q[self.j]
        gram = q.T@q
        rhs = q.T@s
        def residual(x):
            return pairs.T@(self.n*expit(pairs@x)) + self.lam*(gram@x) - rhs
        def jac(x):
            d = pairs@x
            return pairs.T@((self.n*expit(d)*expit(-d))[:,None]*pairs) + self.lam*gram
        x = np.zeros(q.shape[1]) if initial is None else np.linalg.lstsq(q,initial,rcond=None)[0]
        r = root(residual,x,jac=jac,method='hybr',options={'xtol':1e-11})
        if np.linalg.norm(residual(r.x),np.inf) > 8*self.roundoff:
            raise RuntimeError(f'Independent score root residual: {r.message}')
        return q@r.x

    def fit_error(self,f):
        # Strong convexity yields ||theta*-t||_2 <= ||s-grad F(t)||_2 / lambda.
        # A pair contrast has Euclidean norm sqrt(2).
        return (np.linalg.norm(f.residual) + self.roundoff)*np.sqrt(2)/self.lam

    def multiplier(self,tied,u,v):
        a = (tied.residual[u]-tied.residual[v])/2
        r = tied.residual.copy()
        r[u] -= a
        r[v] += a
        # Conservative uncentered bound using the extremal-potential lemma.
        err = np.linalg.norm(r,1) + self.roundoff
        return float(a),float(err)

    def counts(self,i,j):
        return self.exposure[i,j]

    def balance(self,u,v):
        d = self.exposure[u]-self.exposure[v]
        d[[u,v]] = 0
        return float(np.abs(d).sum()/2)

    def exact_tied_at_zero(self,s,u,v):
        """If θ=0 solves the tied equations, its multiplier is exactly half-integral."""
        r = s - self.divergence(self.n*.5)
        if np.all(np.delete(r,[u,v])==0) and r[u]==-r[v]:
            return float(r[u])
        return None

    def sign(self,s,fit,u,v):
        """Strict sign, exact tie, or numerically indeterminate contrast."""
        if self.balance(u,v)==0:
            center = s-self.divergence(self.n*.5)
            return int(np.sign(center[u]-center[v]))
        a0 = self.exact_tied_at_zero(s,u,v)
        if a0 is not None:
            return int(np.sign(a0))
        gap = fit.theta[u]-fit.theta[v]
        return int(np.sign(gap)) if abs(gap)>self.fit_error(fit) else None

    def fit_rank(self,s,f=None):
        return np.argsort(-self.fit(s).theta if f is None else -f.theta,kind='stable')


def contrast(m,u,v):
    c = np.zeros(m)
    c[u],c[v] = 1.,-1.
    return c


def hessian_direction(f,u,v):
    return solve(f.hessian,contrast(len(f.theta),u,v),assume_a='pos',check_finite=False)
