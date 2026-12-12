"""Score fit, rank calibration and membership on the closed simplex."""
import math
import time
from dataclasses import dataclass

import numpy as np
from scipy.linalg import helmert

from .design import BITS
from .generate import hellinger


def support_group(support, d, real=False):
    if real:
        return np.where(support == 1, 0, np.where(support <= 3, 1, 2))
    return (support < d).astype(np.int8)


def rank(n):
    # Exact ceil((1-.10)*(n+1)), including n=0.
    return (9*(n+1) + 9) // 10


def cutoff(a, key, denominator=None):
    n = len(a)
    k = rank(n)
    if k > n:
        return dict(key=key, n=n, rank=k, overflow=True, q=None, ties=0,
                    q_num=None, q_den=denominator, at_max=False, saturates=False), np.inf
    q = np.partition(a, k-1)[k-1].item()
    record = dict(key=key, n=n, rank=k, overflow=False, q=q/(denominator or 1),
                  ties=int(np.count_nonzero(a == q)), q_num=q if denominator else None,
                  q_den=denominator, at_max=bool(q == a.max()), saturates=bool(q == denominator))
    return record, q


@dataclass
class ScoreFit:
    scale: np.ndarray
    whiten: np.ndarray
    pool: np.ndarray
    group: tuple
    bin_n: tuple

    def scores(self, p, y, h):
        # h and p broadcast across any simultaneous candidate axis.
        h = np.broadcast_to(h, y.shape[:-1])
        raw_h = hellinger(p, y)
        raw_z = raw_h / self.scale[h]
        residual = y - p
        tv = .5 * np.sum(np.abs(residual), axis=-1)
        q2 = np.empty_like(raw_h)
        for i in (0, 1):
            mask = h == i
            whitened = np.einsum('ni,ij->nj', residual[mask], self.whiten[i], optimize=False)
            q2[mask] = np.sum(whitened**2, axis=1)
        return {'H': raw_h, 'HX': raw_z, 'L1': tv, 'MX': np.sqrt(q2)}


def fit_scores(p, y, h, g, n_groups):
    d = p.shape[-1]
    raw_h = hellinger(p, y)
    scale = np.array([max(1e-6, float(np.median(raw_h[h == k] if np.any(h == k) else raw_h)))
                      for k in (0, 1)])
    z = raw_h / scale[h]
    basis = helmert(d).T
    r = (y - p) @ basis
    w = []
    for k in (0, 1):
        s = r[h == k] if np.any(h == k) else r
        moment = s.T @ s / len(s)
        eye = np.eye(d-1)
        cholesky = np.linalg.cholesky(.9 * moment + (.1 * np.trace(moment)/(d-1) + 1e-8) * eye)
        w.append(basis @ np.linalg.solve(cholesky, eye).T)
    return ScoreFit(scale, np.stack(w), np.sort(z),
                    tuple(np.sort(z[g == a]) for a in range(n_groups)),
                    tuple(int(np.sum(h == k)) for k in (0, 1)))


def cdf_counts(fit, z, g):
    # Right empirical CDFs: all fit scores equal to z count.
    b = np.searchsorted(fit.pool, z, side='right')
    a = np.empty_like(b)
    for i, sample in enumerate(fit.group):
        m = g == i
        a[m] = np.searchsorted(sample, z[m], side='right')
    return a, b


def transform(n, sizes, a, b, groups, weight):
    """Return integer numerators and ONE exact common denominator across groups.

    The fractions are (N*a+w*b)/(N*(m+w)). Python integers determine the LCM;
    verify int64 budget before any array arithmetic. With m=0 the fractions
    reduce to b/N without floating-point roundoff.
    """
    den_base = math.lcm(*(m + weight for m in sizes))
    den = n * den_base
    if den > np.iinfo(np.int64).max:
        raise OverflowError('CDF common denominator exceeds integer budget')
    mult = np.array([den_base // (m + weight) for m in sizes], dtype=np.int64)
    return (n*a + weight*b) * mult[groups], den


@dataclass
class Calibrated:
    methods: tuple
    q: dict
    cutoffs: dict
    f2_setup_cpu_s: float

    def members(self, scores, h, g, *, timer=None):
        shape = scores['HX'].shape
        mask = np.zeros(shape, np.uint16)
        for m in self.methods:
            if m == 'HX-F2' and timer is not None:
                start = time.process_time()
            s, grouping, qs = self.q[m]
            z = scores[s]
            if grouping == 'pool':
                take = z <= qs[0]
            elif grouping == 'feature':
                take = z <= qs[h]
            else:
                # CDF inverse q is first rejected raw knot, inclusive ties on
                # transformed score by accepting strictly below that raw knot.
                if grouping == 'cdf':
                    take = z < qs[g]
                else:
                    take = z <= qs[g]
            mask |= take.astype(np.uint16) * BITS[m]
            if m == 'HX-F2' and timer is not None:
                timer[0] += time.process_time() - start
        return mask


def calibrate(fit, p, y, h, g, methods, scores=None):
    scores = fit.scores(p, y, h) if scores is None else scores
    qs = {}
    records = {}
    setups = 0.
    if 'HX-F' in methods or 'HX-F2' in methods:
        sz = tuple(map(len, fit.group))
        a, b = cdf_counts(fit, scores['HX'], g)
        knots = np.unique(fit.pool)
        knot_counts = [cdf_counts(fit, knots, np.full(len(knots), i)) for i in range(len(sz))]
    info = {'L1-P': ('L1', 'pool'), 'H-P': ('H', 'pool'), 'HX-P': ('HX', 'pool'),
            'MX-P': ('MX', 'pool'), 'HX-X': ('HX', 'feature'),
            'H-S': ('H', 'support'), 'HX-S': ('HX', 'support')}
    for m in methods:
        if m in ('HX-F', 'HX-F2'):
            t = time.process_time()
            n = len(fit.pool)
            weight = 2 if m == 'HX-F2' else 20
            numerator, den = transform(n, sz, a, b, g, weight)
            rec, q = cutoff(numerator, 'pool', den)
            edges = []
            for i, (a0,b0) in enumerate(knot_counts):
                stair, _ = transform(n, sz, a0, b0, np.full(len(knots), i), weight)
                first_forbidden = np.searchsorted(stair, q, side='right') if not rec['overflow'] else len(knots)
                edges.append(knots[first_forbidden] if first_forbidden < len(knots) else np.inf)
            rec['first_rejected_hx'] = [float(v) if np.isfinite(v) else None for v in edges]
            qs[m] = ('HX', 'cdf', np.array(edges))
            records[m] = [rec]
            if m == 'HX-F2':
                setups = time.process_time() - t
        elif m != 'HX-B':
            s, grouping = info[m]
            groups = ((scores[s], 'pool'),) if grouping == 'pool' else (
                [(scores[s][h == i], i) for i in (0, 1)] if grouping == 'feature' else
                [(scores[s][g == i], i) for i in range(len(fit.group))])
            c = [cutoff(data, key) for data, key in groups]
            qs[m] = (s, grouping, np.array([q for _, q in c]))
            records[m] = [record for record, _ in c]
    if 'HX-B' in methods:
        if len(fit.group) != 2:
            raise ValueError('HX-B is only a diagnostic with literal interior/boundary groups')
        qs['HX-B'] = ('HX', 'support', np.array([qs['HX-P'][2][0], qs['HX-S'][2][1]]))
        records['HX-B'] = [dict(records['HX-P'][0], key=0, from_method='HX-P'),
                           dict(records['HX-S'][1], from_method='HX-S')]
    return Calibrated(methods, qs, records, setups)
