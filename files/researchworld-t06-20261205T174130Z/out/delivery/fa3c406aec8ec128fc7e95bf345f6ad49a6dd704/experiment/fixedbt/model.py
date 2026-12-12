"""Fixed-schedule ridge Bradley--Terry and residual-buffered sign checks."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve
from scipy.sparse.csgraph import connected_components
from scipy.special import expit

EPS = np.finfo(float).eps


@dataclass
class Fit:
    scores: np.ndarray
    gradient: np.ndarray
    iterations: int
    converged: bool
    residual: float
    gap_error: float
    q: float | None = None
    q_error: float | None = None


class Schedule:
    def __init__(self, names, a, b, counts, wins, ridge):
        self.names = names
        self.m = len(names)
        self.a, self.b = a, b
        self.n, self.w = counts.astype(float), wins.astype(float)
        self.N = int(self.n.sum())
        self.ridge = float(ridge)
        assert self.ridge > 0 and self.N > 0 and np.all(a < b)
        self.groups = np.arange(self.m)
        self.pair = np.zeros((self.m, self.m), dtype=float)
        self.pair[a,b] = self.pair[b,a] = self.n
        self.raw_wins = np.bincount(a, self.w, minlength=self.m) + np.bincount(
            b, self.n-self.w, minlength=self.m)
        self.round_pad = 64*EPS*(1+self.N)
        self.tol = max(2e-12, self.round_pad/4)
        # Row-by-edge matrix indices, for an O(edges + vertices^2) dense Hessian.
        self.full_ids = self._ids(a,b,self.m)

    @staticmethod
    def _ids(a,b,m):
        return np.concatenate((a*m+a, b*m+b, a*m+b, b*m+a))

    @classmethod
    def from_rows(cls, rows, ridge, weights=None):
        m = len(rows.names)
        ids = rows.a*m + rows.b
        n = np.bincount(ids, weights=weights, minlength=m*m)
        iy = rows.y if weights is None else rows.y*weights
        w = np.bincount(ids, weights=iy, minlength=m*m)
        e = np.flatnonzero(n)
        return cls(rows.names, e//m, e%m, n[e], w[e], ridge)

    def gradient(self, s, wins):
        d = self.n*expit(s[self.a]-s[self.b])-wins
        return self.ridge*s + np.bincount(self.a, d, minlength=self.m) - np.bincount(
            self.b, d, minlength=self.m)

    def loss_change(self, d, step, w):
        # Stable across nearly flat Newton refinements: evaluate a difference
        # of softplus values without subtracting two large summed objectives.
        return np.dot(self.n, np.log1p(expit(d)*np.expm1(step))) - np.dot(w, step)

    def curvature(self, d):
        return self.n * expit(d) * expit(-d)

    def hessian(self,s):
        e = self.curvature(s[self.a]-s[self.b])
        return np.bincount(self.full_ids, np.concatenate((e,e,-e,-e)), minlength=self.m**2).reshape(
            self.m,self.m) + self.ridge*np.eye(self.m)

    def refit(self, wins=None, start=None, tie=None):
        wins = self.w if wins is None else wins
        if tie is None:
            groups = self.groups
            a,b = self.a,self.b
            m, ids = self.m,self.full_ids
            mult = np.full(m, self.ridge)
        else:
            u,v = sorted(tie)
            groups = self.groups.copy()
            groups[v] = u
            groups[v+1:] -= 1
            m = self.m-1
            a,b = groups[self.a],groups[self.b]
            ids = self._ids(a,b,m)
            mult = np.bincount(groups, minlength=m)*self.ridge
        if start is None:
            s = np.zeros(m)
        else:
            s = np.bincount(groups, weights=start, minlength=m) / np.bincount(groups, minlength=m)

        for i in range(61):
            d = s[a]-s[b]
            dloss = self.n*expit(d)-wins
            g = mult*s + np.bincount(a, dloss, minlength=m) - np.bincount(b, dloss, minlength=m)
            if np.linalg.norm(g, np.inf) <= self.tol or i == 60:
                break
            c = self.curvature(d)
            H = np.bincount(ids, np.concatenate((c,c,-c,-c)), minlength=m*m).reshape(m,m)
            H.flat[::m+1] += mult
            step = solve(H, -g, assume_a='pos', check_finite=False)
            if np.max(np.abs(step)) <= 1e-6:
                s += step
                continue
            # The edge step is bounded to avoid evaluating expm1 in its overflow range.
            alpha = min(1., 8./max(8., np.max(np.abs(step[a]-step[b]))))
            for _ in range(40):
                t = alpha*step
                change = self.loss_change(d, t[a]-t[b], wins) + np.dot(mult*t, s+t/2)
                if change <= 1e-4*alpha*np.dot(g,step):
                    s += t
                    break
                alpha *= .5
            else:
                break

        s = s[groups]
        g = self.gradient(s,wins)
        tangent = g.copy()
        if tie is not None:
            u,v = tie
            q = float((g[v]-g[u])/2)
            tangent[u] = tangent[v] = (g[u]+g[v])/2
            # The tie fit's tangent gradient is a pseudo perturbation with zero
            # coordinate sum after centering. Maximum principle => |q error|
            # <= ||centered tangent||_1/2, since voltage range equals c^T v.
            qerr = float(np.linalg.norm(tangent-tangent.mean(),1)/2 + self.round_pad)
        else:
            q = qerr = None
        residual = float(np.linalg.norm(tangent))
        # Strong convexity plus engineering roundoff pad; not interval arithmetic.
        gaperr = float(np.sqrt(2)*(residual+self.round_pad)/self.ridge)
        return Fit(s,g,i,bool(np.all(np.isfinite(s)) and np.linalg.norm(tangent,np.inf) <= 8*self.tol),
                   residual,gaperr,q,qerr)

    def local_voltage(self, fit, a, b):
        c = np.zeros(self.m)
        c[a],c[b] = 1.,-1.
        v = solve(self.hessian(fit.scores), c, assume_a='pos', check_finite=False)
        return v, float(v[a]-v[b])

    def graph(self):
        ncomp, labels = connected_components(self.pair, directed=False)
        return dict(entrants=self.m, observed_pairs=len(self.n),
                    possible_pairs=self.m*(self.m-1)//2, components=int(ncomp),
                    component_sizes=sorted(np.bincount(labels).tolist(), reverse=True),
                    min_pair_rows=int(self.n.min()), median_pair_rows=float(np.median(self.n)),
                    max_pair_rows=int(self.n.max()), min_entrant_rows=int(self.pair.sum(axis=1).min()),
                    max_entrant_rows=int(self.pair.sum(axis=1).max()))


def sign(fit,a,b):
    gap = float(fit.scores[a]-fit.scores[b])
    if not fit.converged:
        return 'fit_failed'
    return 'positive' if gap > fit.gap_error else 'negative' if gap < -fit.gap_error else 'boundary'


def robust_leader(fit):
    leader = int(np.argmax(fit.scores))
    if not fit.converged or np.any(fit.scores[leader]-np.delete(fit.scores,leader) <= fit.gap_error):
        return None
    return leader


def leader_result(original, fit):
    if original is None:
        return 'baseline_unresolved'
    if not fit.converged:
        return 'fit_failed'
    gap = fit.scores[original] - np.max(np.delete(fit.scores, original))
    if gap < -fit.gap_error:
        return 'crossed'
    return 'retained_strict' if gap > fit.gap_error else 'boundary'


def noise_leader_result(original, fit, model, edited_wins):
    """Resolve only algebraically verified original-leader ties as noncrossings."""
    status = leader_result(original,fit)
    if status != 'boundary':
        return status
    close = np.flatnonzero(np.abs(fit.scores[original]-fit.scores)<=fit.gap_error)
    vs = close[close!=original]
    assert len(vs)>0
    if not all(np.array_equal(np.delete(model.pair[v],[v,original]),
                              np.delete(model.pair[original],[v,original])) for v in vs):
        return 'boundary'
    # With identical third-opponent schedules, fractional win totals decide
    # the exact rank, even when a floating-point score is indistinguishable.
    wins = np.bincount(model.a, edited_wins, minlength=model.m) + np.bincount(
        model.b, model.n-edited_wins, minlength=model.m)
    return 'retained_tie_exact' if np.all(wins[vs]==wins[original]) else 'boundary'


class Editable:
    def __init__(self, model, rows, mask):
        m = model.m
        self.mask = np.asarray(mask, dtype=bool)
        self.y = rows.y
        self.M = int(np.count_nonzero(mask))
        assert np.all((rows.y[mask]==1) | (rows.y[mask]==0))
        edge_dict = np.full(m*m, -1, dtype=int)
        edge_dict[model.a*m+model.b] = np.arange(len(model.a))
        ix = edge_dict[rows.a*m+rows.b]
        assert np.all(ix >= 0)
        self.row_type = 2*ix+(rows.y==1)
        self.capacity = np.bincount(self.row_type[mask], minlength=2*len(model.a))
        self.edge = np.repeat(np.arange(len(model.a)),2)
        self.direction = np.tile(np.array([1.,-1.]),len(model.a))
        self.winner = np.column_stack((model.b,model.a)).ravel()
        self.loser = np.column_stack((model.a,model.b)).ravel()
        self.ids = np.flatnonzero(self.capacity)

    def outcome(self, model, profile):
        return model.w + profile[::2]-profile[1::2]

    def row_outcome(self, model, rows):
        ix = self.row_type[rows]
        return self.outcome(model, np.bincount(ix, minlength=len(self.capacity)))

    def provenance(self, model, profile):
        return [[model.names[self.winner[i]],model.names[self.loser[i]],int(profile[i])]
                for i in np.flatnonzero(profile)]
