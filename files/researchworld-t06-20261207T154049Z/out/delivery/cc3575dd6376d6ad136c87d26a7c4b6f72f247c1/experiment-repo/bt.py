"""Grouped, count-scaled ridge Bradley–Terry and guarded sign checks."""
from dataclasses import dataclass
import math

import numpy as np
from scipy.linalg import cho_factor, cho_solve, LinAlgError
from scipy.special import expit

EPS = np.finfo(float).eps
ROOT2 = math.sqrt(2.)


@dataclass
class Fit:
    theta: np.ndarray
    residual: float
    round_grad: float
    theta_error: float
    obj: float
    steps: int
    status: str

    def receipt(self):
        return dict(status=self.status, residual=self.residual, round_grad=self.round_grad,
                    theta_error=self.theta_error, objective=self.obj, steps=self.steps)


class Design:
    """Stable orientation; each entry is one distinct observed edge."""
    def __init__(self, size, a, b, ridge, weights=None):
        self.size = size
        self.a = np.asarray(a, dtype=np.intp)
        self.b = np.asarray(b, dtype=np.intp)
        self.ridge = float(ridge)
        self.weights = np.ones(size) if weights is None else np.asarray(weights)
        self.diag = np.diag_indices(size)
        if not (self.ridge > 0 and np.isfinite(self.ridge)):
            raise ValueError('ridge must be finite and strictly positive')

    def logits(self, theta):
        return theta[self.a]-theta[self.b]

    def cross(self, values):
        return (np.bincount(self.a, weights=values, minlength=self.size) -
                np.bincount(self.b, weights=values, minlength=self.size))

    def obj(self, t, n, w):
        z = self.logits(t)
        return float(np.dot(w, np.logaddexp(0., -z)) + np.dot(n-w, np.logaddexp(0., z)) +
                     (self.ridge/2)*np.dot(t, self.weights*t))

    def grad_at_z(self, t, n, w, z):
        q = np.where(z >= 0, (n-w)-n*expit(-z), n*expit(z)-w)
        return self.cross(q) + self.ridge*self.weights*t

    def grad(self, t, n, w):
        return self.grad_at_z(t, n, w, self.logits(t))

    def hess_at_z(self, n, z):
        q = n*expit(z)*expit(-z)
        H = np.zeros((self.size,self.size))
        # Collapsed endpoints can share parallel edges and include self loops.
        np.add.at(H, (self.a, self.b), -q)
        np.add.at(H, (self.b, self.a), -q)
        H[self.diag] += (np.bincount(self.a, weights=q, minlength=self.size) +
                         np.bincount(self.b, weights=q, minlength=self.size) + self.ridge*self.weights)
        return H

    def hess(self, t, n):
        return self.hess_at_z(n, self.logits(t))

    def collapsed(self, i, j):
        if i > j:
            i, j = j, i
        ids = np.arange(self.size)
        ids[j] = i
        ids[j+1:] -= 1
        weights = np.bincount(ids, weights=self.weights)
        return Design(self.size-1, ids[self.a], ids[self.b], self.ridge, weights), ids

    def round_grad(self, n, t):
        # Conservative arithmetic cushion, not outward-rounded interval arithmetic.
        return float(128*EPS*(1 + np.sum(n) + self.ridge*np.sum(np.abs(self.weights*t))))

    def fit(self, n, w, start=None):
        n, w = np.asarray(n), np.asarray(w)
        if n.shape != self.a.shape or w.shape != n.shape or not (np.isfinite(n).all() and
                np.isfinite(w).all()) or np.any(w < 0) or np.any(w > n):
            raise ValueError('invalid sufficient statistics')
        t = np.zeros(self.size) if start is None else np.asarray(start).copy()
        status = 'iteration_cap'
        step_no = 0
        floor = max(5e-10, 8*EPS*np.sum(n))
        for step_no in range(80):
            z = self.logits(t)
            g = self.grad_at_z(t, n, w, z)
            if np.linalg.norm(g) < floor:
                status = 'ok'
                break
            try:
                F = cho_factor(self.hess_at_z(n, z), lower=True)
                u = cho_solve(F, g)
            except (LinAlgError, ValueError):
                status = 'hessian_failure'
                break
            obj = self.obj(t, n, w)
            progress = 1e-4*np.dot(g, u)
            # Close to optimum, objective differences can be below machine error.
            if np.linalg.norm(g) < 1e-5 and np.linalg.norm(u) < 1e-5:
                trial = t-u
                if np.linalg.norm(self.grad(trial,n,w)) < np.linalg.norm(g):
                    t = trial
                    continue
            for backtrack in range(30):
                scale = 2.**-backtrack
                trial = t-scale*u
                if self.obj(trial,n,w) <= obj-scale*progress + 16*EPS*(abs(obj)+1):
                    t = trial
                    break
            else:
                status = 'line_search_failure'
                break
        residual = float(np.linalg.norm(self.grad(t,n,w)))
        cb = self.round_grad(n,t)
        err = (residual+cb)/self.ridge
        obj = self.obj(t,n,w)
        return Fit(t, residual, cb, err, obj, step_no, status)


class Board:
    def __init__(self, panel, ridge=1.):
        self.panel = panel
        self.ids = panel.roster
        self.rows = panel.rows
        self.N = len(self.rows)
        self.edges = sorted({(r.a,r.b) for r in self.rows})
        pos = {r:k for k,r in enumerate(self.ids)}
        a, b = zip(*[(pos[a],pos[b]) for a,b in self.edges], strict=True)
        self.design = Design(len(pos), a, b, ridge)
        ix = {edge:k for k,edge in enumerate(self.edges)}
        self.rr = np.array([ix[r.a,r.b] for r in self.rows], dtype=np.intp)
        self.yy2 = np.array([r.y2 for r in self.rows], dtype=np.intp)
        self.cat = 3*self.rr+self.yy2
        self.caps = np.bincount(self.cat,minlength=3*len(self.edges)).reshape(-1,3)
        self.n = self.caps.sum(axis=1)
        self.w = self.caps @ np.array([0.,.5,1.])
        self.clean = self.design.fit(self.n,self.w)
        self.H = self.design.hess(self.clean.theta,self.n)
        self.Hc = cho_factor(self.H, lower=True)
        self.order = sorted(range(len(pos)), key=lambda j: (-self.clean.theta[j], self.ids[j]))
        self.lead = self.order[0]
        self.clean_gap = self.gaps(self.clean.theta, self.lead)
        self.clean_signs = [self.sign(self.clean, self.n,self.w,self.lead,j) for j in self.order[1:]]
        self.eligible = all(s == 'strict_lead' for s in self.clean_signs)

    def gaps(self, theta, leader):
        return theta[leader] - theta

    def guard(self, fit):
        return ROOT2*fit.theta_error + 16*EPS*(1+max(np.abs(fit.theta)))

    def exact_tie(self, n,w,i,j):
        # Centered sufficient statistics are integer 2*w-n. If the vector is zero, theta=0.
        # Otherwise exact exchange symmetry of (the schedule, the centered win totals)
        # forces equal scores by uniqueness. All statistics here are exactly represented.
        a,b = self.design.a,self.design.b
        win2 = self.design.cross(2*w-n)
        if np.all(win2 == 0):
            return 'exact_zero_centered_wins'
        if win2[i] == win2[j]:
            S = np.zeros((len(self.ids),len(self.ids)))
            S[a,b],S[b,a] = n,n
            others = np.arange(len(self.ids))
            others = others[(others != i) & (others != j)]
            if np.array_equal(S[i,others], S[j,others]):
                return 'exact_exchange_symmetry'
        return None

    def sign(self, fit,n,w,i,j):
        if fit.status != 'ok':
            return 'fit_failed'
        g = fit.theta[i]-fit.theta[j]
        e = self.guard(fit)
        if g > e:
            return 'strict_lead'
        if g < -e:
            return 'strict_overtake'
        return self.exact_tie(n,w,i,j) or 'uncertain'

    def classify(self, fit,n,w,leader):
        if fit.status != 'ok':
            return 'unknown', None, None
        gaps = self.gaps(fit.theta,leader)
        gaps[leader] = np.inf
        j = int(np.argmin(gaps))
        g, e = float(gaps[j]), self.guard(fit)
        if g < -e:
            return 'overtake', g, j
        if g > e:
            return 'non_overtake', g, j
        near = np.flatnonzero(gaps <= e)
        if all(self.exact_tie(n,w,leader,k) for k in near):
            return 'non_overtake_exact_tie', g, j
        return 'unknown', g, j

    def replacements(self, ix, new2):
        ix = np.asarray(ix, dtype=np.intp)
        new2 = np.asarray(new2, dtype=np.intp)
        if ix.ndim != 1 or ix.shape != new2.shape or len(np.unique(ix)) != len(ix) or np.any(ix < 0) or np.any(ix >= self.N):
            raise ValueError('invalid edit IDs or repeated record')
        if np.any((new2 != 0) & (new2 != 2)) or np.any(new2 == self.yy2[ix]):
            raise ValueError('illegal replacement')
        return self.w + np.bincount(self.rr[ix],weights=(new2-self.yy2[ix])*.5,minlength=len(self.edges))

    def influence(self, i,j, F=None):
        c = np.eye(len(self.ids))[i]-np.eye(len(self.ids))[j]
        h = cho_solve(self.Hc if F is None else F,c)
        return -self.design.logits(h), c
