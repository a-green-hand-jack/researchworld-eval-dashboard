"""Intervals from a fixed binary predictor; counts in order (score 0, score 1)."""
from functools import lru_cache
import numpy as np
from scipy.special import gammaln
from scipy.stats import chi2, norm

ALPHA = 0.05
EPS = 1e-10  # conservative equality guard for floating-point comparisons
METHODS = ('srs', 'bet', 'sign', 'sidak', 'fisher', 'wald', 'tuned')


def logchoose(n, k):
    with np.errstate(invalid='ignore'):
        return np.where((k >= 0) & (k <= n),
                        gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1), -np.inf)


def tails(m, n):
    """Rows index hypothetical successes K, columns observed successes x.

    Entries outside support are used by the classical inversion. Rows are
    normalized and monotonicity in K is restored at roundoff precision.
    """
    k = np.arange(m + 1)[:, None]
    x = np.arange(n + 1)[None, :]
    pmf = np.exp(logchoose(k, x) + logchoose(m-k, n-x) - logchoose(m, n))
    pmf /= pmf.sum(axis=1, keepdims=True)
    upper = np.minimum(1, np.maximum.accumulate(np.cumsum(pmf[:, ::-1], axis=1)[:, ::-1], axis=0))
    lower = np.minimum(1, np.maximum.accumulate(np.cumsum(pmf, axis=1)[::-1], axis=0)[::-1])
    return upper, lower


def invert(table, x, a):
    pu, pl = table
    x = np.asarray(x)
    L = np.sum(pu[:, x] < a-EPS, axis=0)
    U = pu.shape[0]-1 - np.sum(pl[:, x] < a-EPS, axis=0)
    return np.stack((L, U), axis=-1)


def min_total(p, q, start, c):
    """Min over i+j satisfying p_i q_j >= c, p,q increasing; no grid of pairs."""
    i = np.flatnonzero(p >= c)
    j = np.searchsorted(q, c / p[i], side='left')
    good = j < len(q)
    return start + np.min(i[good] + j[good]) if np.any(good) else np.inf


@lru_cache
def fisher_cutoff(a):
    return np.exp(-chi2.isf(a, 4)/2)


def stratified(M, ns, xs, tables, alpha=ALPHA):
    """Return endpoint pairs in integer total units, Fisher then Sidak."""
    active = [h for h in range(2) if ns[h] > 0]
    a = alpha / 2
    if not active:
        out = (0, sum(M))
        return out, out
    if len(active) == 1:
        h = active[0]
        L, U = invert(tables[h], xs[h], a)
        out = (L, U + M[1-h])
        return out, out
    c = fisher_cutoff(a) - EPS
    lo, hi = xs.sum(), xs.sum() + sum(M) - ns.sum()
    pu, pl = [], []
    for h in active:
        # Enforce observed finite-population support; simultaneously reverse the
        # grid and lower tails so both searches use nondecreasing arrays.
        x = xs[h]
        take = slice(x, x+M[h]-ns[h]+1)
        pu.append(tables[h][0][take, x])
        pl.append(tables[h][1][take, x][::-1])
    f = (min_total(*pu, lo, c), -min_total(*pl, -hi, c))
    b = -np.expm1(np.log1p(-alpha)/(2*len(active)))
    rect = sum(invert(tables[h], xs[h], b) for h in active)
    return f, tuple(rect)


def ppi_betting(M, n, xs, ns, residual_order, alpha=ALPHA):
    """PPI finite mean corollary B.1 with running-max tests of Prop E.3.

    z=(Y-F+1)/2. Invert on the feasible prevalence lattice by bisection.
    Evaluation is vectorized over draws and histories, not over candidate totals.
    """
    m = sum(M)
    n = int(n)
    out = np.empty((len(xs), 2), dtype=int)
    for l in range(0, len(xs), 256):
        ix = slice(l, l+256)
        z = (residual_order[ix] + 1.) / 2
        # Std estimate centers every past draw at the current regularized mean.
        t = np.arange(1, n+1)
        s = np.cumsum(z, axis=1)
        sq = np.cumsum(z*z, axis=1)
        center = (.5+s)/(1+t)
        v = (0.25 + sq - 2*center*s + t*center**2)/(1+t)
        v = np.column_stack((np.full(len(z), .25), v[:, :-1]))
        rate = np.sqrt(2*np.log(2/alpha)/(n*v))
        sp = np.column_stack((np.zeros(len(z)), s[:, :-1]))
        lower = xs[ix].sum(axis=1)
        upper = lower+m-n

        def rejected(T, direction):
            mu = np.clip(((T[:, None]-M[1]+m)/2 - sp)/(m-t+1), 0, 1)
            q = mu if direction == 1 else 1-mu
            with np.errstate(divide='ignore'):
                step = np.minimum(rate, .5/q)
            logw = np.log1p(step*direction*(z-mu))
            return np.max(np.cumsum(logw, axis=1), axis=1) > np.log(2/alpha)+EPS

        L, U = lower.copy(), upper+1
        while np.any(L < U):
            mid = (L+U)//2
            move = (L < U) & rejected(mid, 1)
            U = np.where((L < U) & ~move, mid, U)
            L = np.where(move, mid+1, L)
        out[ix, 0] = L
        L, U = lower-1, upper.copy()
        while np.any(L < U):
            mid = (L+U+1)//2
            move = (L < U) & rejected(mid, -1)
            U = np.where(move, mid-1, U)
            L = np.where((L < U) & ~move, mid, L)
        out[ix, 1] = U
    return out


def all_intervals(M, ns, xs, residual_order, alpha=ALPHA):
    """Evaluate on aligned draws with common n. No population labels are passed."""
    n = ns[0].sum()
    assert len(ns) == len(xs) and np.all(ns.sum(axis=1) == n) and n >= 2
    m = sum(M)
    x = xs.sum(axis=1)
    table = tails(m, n)
    srs = invert(table, np.arange(n+1), alpha/2)[x]
    errors = invert(table, np.arange(n+1), alpha/4)
    fn, fp = errors[xs[:, 0]], errors[ns[:, 1]-xs[:, 1]]
    sign = np.column_stack((M[1] + fn[:, 0]-np.minimum(fp[:, 1], M[1]),
                            M[1] + np.minimum(fn[:, 1], M[0])-fp[:, 0]))
    sign[:, 0] = np.maximum(sign[:, 0], x)
    sign[:, 1] = np.minimum(sign[:, 1], x+m-n)
    # Tails for each realized allocation are shared by all draws at that allocation.
    fisher, sidak = (np.empty_like(srs) for _ in range(2))
    for n1 in np.unique(ns[:, 1]):
        ids = np.flatnonzero(ns[:, 1] == n1)
        ns_ = ns[ids[0]]
        ts = [tails(M[h], ns_[h]) if ns_[h] else None for h in range(2)]
        distinct, inv = np.unique(xs[ids], axis=0, return_inverse=True)
        fs, ss = zip(*(stratified(M, ns_, sample, ts, alpha) for sample in distinct))
        fisher[ids] = np.asarray(fs)[inv]
        sidak[ids] = np.asarray(ss)[inv]
    bet = ppi_betting(M, n, xs, ns, residual_order, alpha)
    q = M[1]/m
    slope = np.zeros(len(xs))
    both = (ns > 0).all(axis=1)
    slope[both] = xs[both, 1]/ns[both, 1] - xs[both, 0]/ns[both, 0]
    estimate = x/n + slope*(q-ns[:, 1]/n)

    def wald(beta, center):
        residual_total = x-beta*ns[:, 1]
        residual_sq = x-2*beta*xs[:, 1]+beta**2*ns[:, 1]
        v = np.maximum(0, (residual_sq-residual_total**2/n)/(n-1))
        hw = norm.isf(alpha/2)*np.sqrt((1-n/m)*v/n)
        return np.clip(np.column_stack((center-hw, center+hw)), 0, 1)

    pairs = [srs/m, bet/m, sign/m, sidak/m, fisher/m, wald(0, x/n), wald(slope, estimate)]
    return np.stack(pairs, axis=1), estimate
