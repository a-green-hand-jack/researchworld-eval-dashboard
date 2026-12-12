"""Integer-score first-place certificates for mean, median and Borda."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

RULES = ('mean', 'median', 'borda')
SCALE = 10**12


def lattice(x, scale=SCALE):
    return np.rint(x * scale).astype(np.int64)


def twice_median(x, axis=-1):
    m = x.shape[axis]
    a, b = (m - 1) // 2, m // 2
    z = np.partition(x, (a, b), axis=axis)
    return z.take(a, axis=axis) + z.take(b, axis=axis)


def upper_median(x, axis=-1):
    z = np.partition(x, x.shape[axis] // 2, axis=axis)
    return z.take(x.shape[axis] // 2, axis=axis)


def descending(a):
    # Tie-break by original column order throughout.
    return np.argsort(-a, axis=-1, kind='stable')


@lru_cache(None)
def subsets(m):
    ss = [s for k in range(m+1) for s in combinations(range(m), k)]
    mask = np.zeros((len(ss), m), dtype=np.int64)
    for idx, s in enumerate(ss):
        mask[idx, list(s)] = 1
    return ss, mask


@dataclass
class Answer:
    support: tuple[int, ...] | None
    method: str
    lower: int | None
    upper: int | None = None
    static_upper: int | None = None
    solver: dict | None = None
    status: str = 'optimal'

    @property
    def k(self):
        return None if self.support is None or self.status != 'optimal' else len(self.support)

    def record(self):
        doc = {'k': self.k, 'status': self.status, 'method': self.method}
        if self.support is not None:
            doc['support'] = sorted(self.support)
        if self.lower is not None:
            doc['lower'] = self.lower
        if self.upper is not None:
            doc['upper'] = self.upper
        if self.static_upper is not None:
            doc['static_upper'] = self.static_upper
        if self.solver is not None:
            doc['solver'] = self.solver
        return doc


def impossible(method):
    return Answer(None, method, None, status='impossible')


def optimal(s, method, lower=None, upper=None, static=None, solver=None):
    s = tuple(map(int, s))
    return Answer(s, method, len(s) if lower is None else lower,
                  len(s) if upper is None else upper, static, solver)


def sorted_prefix(a, needed):
    if needed <= 0:
        return ()
    order = descending(a)
    prefix = np.cumsum(a[order])
    k = int(prefix.searchsorted(needed, 'left')) + 1
    return tuple(map(int, order[:k])) if k <= len(order) else None


def median_order(x, u, need, h):
    """Need h coordinates at or above an inclusive integer score threshold."""
    s = h - np.count_nonzero(x >= need)
    if s <= 0:
        return optimal((), 'order_statistic')
    eligible = np.flatnonzero((x < need) & (u >= need))
    if len(eligible) < s:
        return impossible('order_statistic')
    return optimal(eligible[:s], 'order_statistic')


def even_median(x, u, need):
    """Minimize upgrades clearing both nested count thresholds at an endpoint."""
    if x.size % 2:
        raise ValueError('expected even task count')
    h = len(x)//2
    if twice_median(x) >= need:
        return optimal((), 'even_median_thresholds')
    if twice_median(u) < need:
        return impossible('all_endpoint_failure')
    if len(x) <= 8:
        supports, mask = subsets(len(x))
        sums = twice_median(np.where(mask, u, x))
        s = supports[np.flatnonzero(sums >= need)[0]]
        return optimal(s, 'enumeration')
    a = np.unique(np.r_[x, u])
    b = np.maximum(a, need - a)
    x_l, x_h = x >= a[:, None], x >= b[:, None]
    u_l, u_h = u >= a[:, None], u >= b[:, None]
    dl = np.maximum(h+1 - x_l.sum(axis=1), 0)
    dh = np.maximum(h - x_h.sum(axis=1), 0)
    up_l, up_h = u_l & ~x_l, u_h & ~x_h
    nb = (up_l & up_h).sum(axis=1)
    feasible = (dl <= up_l.sum(axis=1)) & (dh <= up_h.sum(axis=1))
    k = np.maximum.reduce([dl, dh, dl + dh - nb])
    i = int(np.argmin(np.where(feasible, k, len(x)+1)))
    assert feasible[i]
    both = np.flatnonzero(up_l[i] & up_h[i])[:max(dl[i], dh[i])]
    only_l = np.flatnonzero(up_l[i] & ~up_h[i])[:max(0, dl[i]-len(both))]
    only_h = np.flatnonzero(up_h[i] & ~up_l[i])[:max(0, dh[i]-len(both))]
    s = np.r_[both, only_l, only_h]
    assert len(s) == k[i]
    return optimal(s, 'even_median_thresholds')


def credits(p, x):
    """Twice the pairwise points of row p against each score in x."""
    return (p > x).astype(np.int64) + (p >= x)


def borda_solve(a, need, g, static_need):
    """All rows in a are rival constraints (individual positive deficits)."""
    m = len(g)
    static = sorted_prefix(g, static_need)
    static_n = len(static) if static is not None else None
    if not len(need):
        return optimal((), 'already_wins', static=static_n)
    if not np.all(a.sum(axis=1) >= need):
        assert static is None
        return impossible('all_endpoint_failure')
    order = descending(a)
    sorted_a = np.take_along_axis(a, order, axis=1)
    row_min = 1 + (np.cumsum(sorted_a, axis=1) < need[:, None]).sum(axis=1)
    lower = int(row_min.max())
    # General-purpose fast certificates, not single-rival success criteria.
    all_order = descending(g)
    trial = [all_order[:lower], *(order[i, :lower] for i in np.flatnonzero(row_min == lower))]
    seen = set()
    for s in trial:
        key = tuple(sorted(s))
        if key not in seen:
            seen.add(key)
            if np.all(a[:, s].sum(axis=1) >= need):
                return optimal(s, 'single_rival_lower_witness', lower, lower, static_n)
    if m <= 8:
        ss, mask = subsets(m)
        # Filter out impossible budget levels and screen the most demanding rival first.
        lo = next(i for i, s in enumerate(ss) if len(s) >= lower)
        hi = len(ss) if static_n is None else 1 + max(i for i, s in enumerate(ss) if len(s) <= static_n)
        mask_ = mask[lo:hi]
        j = int(np.argmax(row_min))
        ids = np.flatnonzero((mask_ @ a[j]) >= need[j]) + lo
        winners = np.all((mask[ids] @ a.T) >= need, axis=1)
        k = ids[np.flatnonzero(winners)[0]]
        return optimal(ss[k], 'borda_enumeration', lower, len(ss[k]), static_n)
    # Monotonicity also gives an explicit feasible upper bound from the g ordering.
    p = np.cumsum(a[:, all_order], axis=1)
    greedy_upper = int(1 + np.max((p < need[:, None]).sum(axis=1)))
    upper = min(greedy_upper, static_n if static_n is not None else m)
    if lower == upper:
        return optimal(all_order[:upper], 'borda_matching_bounds', lower, upper, static_n)
    opt = milp(np.ones(m), integrality=np.ones(m), bounds=Bounds(0, 1),
               constraints=[LinearConstraint(a, need, np.inf),
                            LinearConstraint(np.ones(m), lower, upper)],
               options={'mip_rel_gap': 0.0, 'time_limit': 120.0})
    dual = getattr(opt, 'mip_dual_bound', None)
    diagnostics = {'code': int(opt.status), 'message': str(opt.message),
                   'nodes': getattr(opt, 'mip_node_count', None),
                   'dual': None if dual is None or not np.isfinite(dual) else float(dual)}
    if opt.x is not None:
        s = np.flatnonzero(opt.x > .5)
        integrality = np.max(np.abs(opt.x - np.rint(opt.x))) < 1e-6
        feasible = integrality and lower <= len(s) <= upper and np.all(a[:, s].sum(axis=1) >= need)
        if feasible and opt.status == 0 and dual is not None and abs(dual-len(s)) < 1e-6 and abs(opt.fun-len(s)) < 1e-6:
            return optimal(s, 'borda_milp', lower, upper, static_n, diagnostics)
        if feasible:
            return Answer(tuple(map(int, s)), 'borda_milp', lower, len(s), static_n, diagnostics, 'unresolved')
    return Answer(tuple(map(int, all_order[:upper])), 'borda_milp', lower, upper, static_n, diagnostics, 'unresolved')


class Board:
    def __init__(self, x):
        self.x = x
        self.n, self.m = x.shape
        assert self.n > 1 and self.m > 0 and x.dtype == np.int64
        self.scores = {
            'mean': x.sum(axis=1),
            'median': twice_median(x),
            'upper_median': upper_median(x),
            'borda': (2 * (rankdata(x, method='average', axis=0) - 1)).astype(np.int64).sum(axis=1),
        }
        self.ranks = {r: rankdata(-s, method='min').astype(np.int64) for r, s in self.scores.items()}
        self.best = {r: descending(s)[:2] for r, s in self.scores.items()}
        self.sorted = np.sort(x, axis=0).T.copy()

    def highest_rival(self, p, rule):
        i, j = self.best[rule]
        return j if i == p else i

    def rival_score(self, p, rule):
        return int(self.scores[rule][self.highest_rival(p, rule)])

    def case(self, p, u, cofirst=False):
        assert len(u) == self.m and np.all(u >= self.x[p])
        return Case(self, p, u, cofirst)

    def replay(self, p, y, rule, cofirst, rerank=False):
        """Check the actual score vector, without the optimization coefficients."""
        if rule == 'mean':
            gap = y.sum() - self.rival_score(p, rule)
        elif rule == 'median':
            q = np.sort(y)
            gap = q[(self.m-1)//2] + q[self.m//2] - self.rival_score(p, rule)
        elif rule == 'upper_median':
            gap = np.sort(y)[self.m//2] - self.rival_score(p, rule)
        elif rerank:
            new = self.x.copy()
            new[p] = y
            ranks = (2 * rankdata(new, method='average', axis=0)).sum(axis=1).astype(np.int64)
            gap = ranks[p] - max(np.delete(ranks, p))
        else:
            # Remove the old row and add the new row to the ordered task columns.
            # Re-evaluate every rival's points against the actual vector y.
            old = self.x[p]
            low = np.array([v.searchsorted(z, 'left') for v, z in zip(self.sorted, y, strict=True)]) - (old < y)
            high = np.array([v.searchsorted(z, 'right') for v, z in zip(self.sorted, y, strict=True)]) - (old <= y)
            rival_scores = self.scores['borda'] - ((self.x > old).sum(axis=1) + (self.x >= old).sum(axis=1))
            rival_scores += (self.x > y).sum(axis=1) + (self.x >= y).sum(axis=1)
            rival_scores[p] = -1
            gap = (low + high).sum() - rival_scores.max()
        return bool(gap >= 0 if cofirst else gap > 0)


class Case:
    def __init__(self, board, p, u, cofirst):
        self.board, self.p, self.u, self.cofirst = board, p, u, cofirst
        self.x = board.x[p]
        self.step = 0 if cofirst else 1

    def threshold(self, rule):
        return self.board.rival_score(self.p, rule) + self.step

    @property
    @lru_cache(maxsize=1)
    def margin(self):
        b, p = self.board, self.p
        need = self.threshold('borda') - b.scores['borda'][p]  # no displacement upper bound
        deficits = b.scores['borda'] - b.scores['borda'][p] + self.step
        deficits[p] = 0
        active = deficits > 0
        # Sum end-to-end credit gains over the whole roster without computing inactive constraints.
        g = np.array([int(v.searchsorted(hi, 'left') + v.searchsorted(hi, 'right'))
                      - int(v.searchsorted(lo, 'left') + v.searchsorted(lo, 'right')) - 2 * (hi > lo)
                      for v, hi, lo in zip(b.sorted, self.u, self.x, strict=True)], dtype=np.int64)
        # Moving above one's original slot changes self credit by 1, not 2.
        g += self.u > self.x
        peer = b.x[active]
        inc = credits(self.u, peer) - credits(self.x, peer)
        return inc + g, deficits[active], g, int(need)

    def solve(self, rule):
        needed = self.threshold(rule)
        if rule == 'mean':
            s = sorted_prefix(self.u - self.x, needed - self.x.sum())
            answer = impossible('sum_prefix') if s is None else optimal(s, 'sum_prefix')
        elif rule == 'upper_median':
            answer = median_order(self.x, self.u, needed, (len(self.x)+1)//2)
        elif rule == 'median':
            m = len(self.x)
            answer = (median_order(self.x, self.u, (needed+1)//2, m//2+1) if m % 2
                      else even_median(self.x, self.u, needed))
        elif rule == 'borda':
            answer = borda_solve(*self.margin)
        else:
            raise ValueError(rule)
        assert self.replay(rule, answer.support) if answer.support is not None else not self.replay(rule, range(len(self.x)))
        return answer

    def replay(self, rule, support, rerank=False):
        indices = list(support)
        y = self.x.copy()
        y[indices] = self.u[indices]
        return self.board.replay(self.p, y, rule, self.cofirst, rerank)
