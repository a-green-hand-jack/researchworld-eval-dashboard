"""Finite-frame count experiments, interval tables and integer certificates."""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import comb

import numpy as np

D = 1 << 40  # common-uniform cells; powers of two also permit exact double conversion
DP = 1 << 88  # lower rounding of prior masses (design-law risk certificate)
ALPHA = .05
LAWS = ('directional', 'neutral', 'reverse', 'rare')


def choose(N, n):
    return comb(N, n) if 0 <= n <= N else 0


@lru_cache(maxsize=64)
def urn(N, n):
    """Rows indexed by population positive total; columns by sample positives."""
    W = comb(N, n)
    h = np.array([[choose(k, x) * choose(N-k, n-x) for x in range(n+1)]
                  for k in range(N+1)], dtype=np.int64 if W.bit_length() < 63 else object)
    return h, W


def feasible(N0, N1, n):
    return range(max(0, n-N0), min(n, N1)+1)


def allocation_weights(N0, N1, n):
    W = comb(N0+N1, n)
    return {i: Fraction(comb(N0, n-i)*comb(N1, i), W) for i in feasible(N0,N1,n)}


class Experiment:
    """Integer likelihood blocks indexed by total t, with rows K1 increasing.

    Mode full: (X0,X1) in C order, X1 fastest. Count: total X0+X1, retains
    conditional coverage rows for every composition. Joint: concatenated full
    columns in increasing allocation n1, with unconditional SRS row weights.
    Use N1=n1=0 for the pooled single-hypergeometric experiment.
    """
    def __init__(self, N0, N1, n, n1=0, mode='full'):
        assert 0 <= n <= N0+N1 and n1 in feasible(N0, N1, n)
        self.N0, self.N1, self.N, self.n, self.n1 = N0, N1, N0+N1, n, n1
        self.mode = mode
        ns = feasible(N0,N1,n) if mode == 'joint' else (n1,)
        self.parts = []
        for i in ns:
            H0, W0 = urn(N0,n-i)
            H1, W1 = urn(N1,i)
            s = np.add.outer(np.arange(n-i+1), np.arange(i+1)).ravel()
            self.parts.append((i, H0, H1, W0*W1, s))
        self.W = comb(self.N,n) if mode == 'joint' else self.parts[0][3]
        self.s = np.arange(n+1) if mode == 'count' else np.concatenate([p[-1] for p in self.parts])
        self.X = self.s.size
        self.miss = self.N - n
        self.ub = self.s + self.miss
        self.totals = range(self.N+1)
        self.K1 = [np.arange(max(0,t-N0), min(t,N1)+1) for t in self.totals]
        self.blocks = [self._block(t) for t in self.totals]

    def _block(self, t):
        k = self.K1[t]
        rows = []
        for _, H0, H1, w, s in self.parts:
            l, r = H0[t-k], H1[k]
            if w.bit_length() >= 63:
                l, r = l.astype(object), r.astype(object)
            a = (l[:,:,None] * r[:,None,:]).reshape(len(k),-1)
            if self.mode == 'count':
                a = np.column_stack([a[:,s==j].sum(axis=1) for j in range(self.n+1)])
            rows.append(a)
        return rows[0] if len(rows)==1 else np.concatenate(rows, axis=1)

    def design(self, law):
        """Integer lower bounds on *unconditional-over-K* observation masses, /D.

        Exact rational prior with a lower rounding by DP on each K; after exact
        likelihood multiplication, lower round again on the common D grid.
        Thus 1 - sum(m)/D bounds the missing probability mass for risk audits.
        """
        aggregate = np.zeros(self.X, dtype=object)
        for t, (ks, a) in enumerate(zip(self.K1, self.blocks)):
            base = [comb(self.N0,t-int(k))*comb(self.N1,int(k)) for k in ks]
            z = comb(self.N,t)
            assert sum(base) == z
            if law in ('neutral', 'rare'):
                num, den = ((1, self.N+1) if law == 'neutral' else
                            (comb(self.N-t+8,8), comb(self.N+9,9)))
                p = [v*num*DP//(z*den) for v in base]
            elif law in ('directional','reverse'):
                exps = ks-ks[0] if law == 'directional' else ks[-1]-ks
                enrich = [v*9**int(k) for v,k in zip(base,exps)]
                zz = sum(enrich)
                p = [(v*zz + e*z)*DP//(2*(self.N+1)*z*zz) for v,e in zip(base,enrich)]
            else:
                raise ValueError(law)
            aggregate += np.asarray(p, dtype=object) @ a
        return np.asarray(aggregate * D // (self.W*DP), dtype=np.int64)

    def composition(self, K):
        k0,k1 = K
        t = k0+k1
        k = k1-int(self.K1[t][0])
        return self.blocks[t][k]

    def reflected_observations(self):
        lengths = ([self.X] if self.mode == 'count' else [len(p[-1]) for p in self.parts])
        offsets = np.cumsum([0]+lengths)
        return np.concatenate([np.arange(hi-1,lo-1,-1) for lo,hi in zip(offsets[:-1],offsets[1:])])


@dataclass
class Table:
    """Integer endpoint CDFs at t=0,...,N-1, rows; observation columns."""
    a: np.ndarray
    b: np.ndarray

    @staticmethod
    def logical(e):
        t = np.arange(e.N)[:,None]
        return Table(D*(t>=e.s), D*(t>=e.ub))

    @staticmethod
    def inverted(e, q):
        """Hull {t:q[t,x]>r}; when empty use lower logical singleton."""
        q = np.asarray(q, dtype=np.int64)
        t = np.arange(e.N+1)[:,None]
        assert np.all(q[(t<e.s)|(t>e.ub)] == 0)
        running = np.maximum.accumulate(q,axis=0)
        tail = np.maximum.accumulate(q[::-1],axis=0)[::-1]
        a = running[:-1] + (D-running[-1])*(t[:-1] >= e.s)
        b = np.where(t[:-1] >= e.s, D-tail[1:], 0)
        return Table(a,b)

    @staticmethod
    def endpoints(e, L, U):
        t = np.arange(e.N)[:,None]
        return Table(D*(t>=L), D*(t>=U))

    def q(self):
        n = self.a.shape[1]
        return np.vstack((self.a, np.full(n,D))) - np.vstack((np.zeros(n,dtype=np.int64),self.b))

    def d(self):
        return (self.a-self.b).sum(axis=0)  # expected integer endpoint difference times D

    def draw(self, x, u):
        # A linear search over t for all Monte Carlo draws, chunked by caller.
        assert len(x)==len(u)
        return np.sum(self.a[:,x]<=u,axis=0), np.sum(self.b[:,x]<=u,axis=0)

    def verify_shape(self, e):
        t = np.arange(e.N)[:,None]
        for h in (self.a,self.b):
            assert h.shape == (e.N,e.X) and np.issubdtype(h.dtype,np.integer)
            assert np.all((0<=h)&(h<=D)) and np.all(np.diff(h,axis=0)>=0)
            assert np.all(h[t<e.s]==0) and np.all(h[t>=e.ub]==D)
        assert np.all(self.a>=self.b)

    def reflect(self, e):
        p = e.reflected_observations()
        return Table(D-self.b[::-1,p], D-self.a[::-1,p])


def exact_dot(a, b):
    """Use native int64 when the *whole sum* is known to fit, else Python ints.

    Single likelihood rows sum to at most e.W, supplied implicitly in maximum
    entry bound times column count here. Both arrays in current uses are nonnegative.
    """
    bmax = int(np.max(b, initial=0)); amax = int(np.max(a, initial=0))
    if not amax or not bmax:
        # A zero product does not justify casting the other operand: some
        # hypergeometric numerators and dual multipliers exceed int64.
        return np.zeros(a.shape[:-1],dtype=np.int64)
    if amax*bmax*a.shape[-1] <= np.iinfo(np.int64).max:
        return np.asarray(a,dtype=np.int64) @ np.asarray(b,dtype=np.int64)
    return np.asarray(a,dtype=object) @ np.asarray(b,dtype=object)


def audit(e, table):
    table.verify_shape(e)
    q = table.q()
    low, arg = (D*e.W+1, None)
    audit_rows = []
    for t,a in enumerate(e.blocks):
        live = (e.s<=t)&(t<=e.ub)
        c = np.asarray(exact_dot(a[:,live],q[t,live]))
        k = int(np.argmin(c))
        audit_rows.append(c)
        if int(c[k]) < low:
            K1 = int(e.K1[t][k]); low,arg = int(c[k]), (t-K1,K1)
    c = Fraction(low, D*e.W)
    return c, arg, audit_rows


def repair(e, table):
    """If needed, mix with logical with dyadic upward rounding of mixture weight.

    Round mixed L CDF up and U CDF down to the grid (outward endpoints), so
    coverage is no lower than the exact mixture. Re-audit final deployed CDFs.
    """
    old, arg, rows = audit(e,table)
    target = Fraction(19,20)
    if old>=target:
        return table, {'coverage_before':float(old), 'coverage_min':float(old),
                       'exact_min':str(old),'argmin':arg,'mix_cells':0}, rows
    lam = (target-old)/(1-old)
    mix = (D*lam.numerator+lam.denominator-1)//lam.denominator
    log = Table.logical(e)
    aa = ((D-mix)*table.a.astype(object) + mix*log.a.astype(object) + D-1)//D
    bb = ((D-mix)*table.b.astype(object) + mix*log.b.astype(object))//D
    table = Table(aa.astype(np.int64),bb.astype(np.int64))
    new, arg, rows = audit(e,table)
    if new<target:
        raise ArithmeticError('repaired coverage is below nominal')
    return table, {'coverage_before':float(old),'coverage_min':float(new),
                   'exact_min':str(new),'argmin':arg,'mix_cells':mix}, rows


def design_risk(e, table, m):
    """Outward mathematical bracket using quantized lower observation masses."""
    lo = Fraction(int(exact_dot(m,table.d())), D*D*e.N)
    hi = lo+Fraction((D-int(m.sum()))*e.miss,D*e.N)
    return lo,hi


def fixed_risk(e, table, K):
    m = e.composition(K)
    t = sum(K)
    return (Fraction(int(exact_dot(m,table.d())),e.W*D*e.N),
            Fraction(int(exact_dot(m,table.q()[t])),e.W*D))


def fixed_m(e, K):
    return np.asarray((e.composition(K).astype(object)*D)//e.W,dtype=np.int64)


def tv_floor(e, K):
    """Exact per-frame total-variation floor, using exact likelihood numerators."""
    m = e.composition(K)
    if (2*e.W).bit_length() >= 63:
        m = m.astype(object)
    d = sum(max(0,38*e.W-20*int(np.min(np.abs(a-m).sum(axis=1)))) for a in e.blocks)
    return max(Fraction(0),Fraction(d-40*e.W,40*e.W*e.N))


def projected_table(table, e):
    return Table(table.a[:,e.s],table.b[:,e.s])
