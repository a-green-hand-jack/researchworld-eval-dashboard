"""Saturated-support oracles. Cardinal outputs are sum and twice median; Borda doubled."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations

import numpy as np

RULES = ('mean', 'median', 'borda')


@dataclass(frozen=True)
class Answer:
    k: int | None
    support: tuple
    margin: int
    proof: str
    nodes: int = 0


def med2(x):
    d = x.shape[-1]
    a, b = (d - 1) // 2, d // 2
    z = np.partition(x, (a, b), axis=-1)
    return z[..., a] + z[..., b]


def prefix(weights, needed):
    if needed <= 0:
        return 0, np.empty(0, dtype=np.int64)
    order = np.argsort(-weights, kind='stable')
    p = np.searchsorted(np.cumsum(weights[order]), needed)
    return (None, order) if p == len(weights) else (int(p + 1), order[:p + 1])


def is_win(margin, weak):
    return margin >= 0 if weak else margin > 0


def active(x, u):
    return np.flatnonzero(u > x)


def with_support(x, u, support):
    result = x.copy()
    cols = list(support)
    result[cols] = u[cols]
    return result


def mean(x, u, rival, weak=False):
    base = int(x.sum())
    k, support = prefix(u - x, rival - base + (not weak))
    if k is None:
        return Answer(None, tuple(active(x, u)), int(u.sum()) - rival, 'full_support_failure')
    return Answer(k, tuple(support), base + int((u - x)[support].sum()) - rival,
                  'baseline' if k == 0 else 'largest_lifts')


def median(x, u, rival, weak=False):
    base = int(med2(x)) - rival
    if is_win(base, weak):
        return Answer(0, (), base, 'baseline')
    full = int(med2(u)) - rival
    if not is_win(full, weak):
        return Answer(None, tuple(active(x, u)), full, 'full_support_failure')
    d = len(x)
    if d % 2:
        # 2 * middle >= rival + 1 (strict) or rival (weak).
        threshold = (rival + (not weak) + 1) // 2
        needed = d // 2 + 1 - np.count_nonzero(x >= threshold)
        chosen = np.flatnonzero((x < threshold) & (u >= threshold))[:needed]
        assert len(chosen) == needed and needed > 0
        return Answer(int(needed), tuple(chosen), int(med2(with_support(x, u, chosen))) - rival,
                      'odd_crossings')
    candidates = np.unique(np.concatenate((x, u)))
    upper_required = rival + (not weak) - candidates
    lo0 = x >= candidates[:, None]; hi0 = x >= upper_required[:, None]
    a = (~lo0) & (u >= candidates[:, None]); b = (~hi0) & (u >= upper_required[:, None])
    p = np.maximum(0, d // 2 + 1 - lo0.sum(axis=1))
    q = np.maximum(0, d // 2 - hi0.sum(axis=1))
    shared = (a & b).sum(axis=1)
    count = np.where((p <= a.sum(axis=1)) & (q <= b.sum(axis=1)),
                     np.maximum(np.maximum(p, q), p + q - shared), d + 1)
    j = int(count.argmin())
    common = np.flatnonzero(a[j] & b[j])[:min(p[j], q[j])]
    ta = a[j].copy(); tb = b[j].copy()
    ta[common] = False; tb[common] = False
    first = np.flatnonzero(ta)[:p[j] - len(common)]
    tb[first] = False
    second = np.flatnonzero(tb)[:q[j] - len(common)]
    chosen = np.sort(np.concatenate((common, first, second)))
    assert len(chosen) == count[j] <= d
    margin = int(med2(with_support(x, u, chosen))) - rival
    assert is_win(margin, weak)
    return Answer(int(count[j]), tuple(chosen), margin, 'even_two_quotas')


@lru_cache(maxsize=None)
def supports(d):
    """Mask enumeration is sorted by size, then by increasing index tuple."""
    combos = tuple(s for k in range(d + 1) for s in combinations(range(d), k))
    mask = np.zeros((len(combos), d), dtype=np.int32)
    for i, s in enumerate(combos):
        mask[i, list(s)] = 1
    return combos, mask


def search_fixed(coef, req, k, limit=2_000_000):
    """Exact deterministic decision search, optimized by suffix top-k bound per rival."""
    _, d = coef.shape
    order = np.argsort(-coef.sum(axis=0), kind='stable')
    a = coef[:, order]
    # upper[position, remaining choices, constraint]
    upper = np.zeros((d + 1, k + 1, len(req)), dtype=np.int32)
    for j in range(d - 1, -1, -1):
        upper[j, 1:] = np.maximum(upper[j + 1, 1:], upper[j + 1, :-1] + a[:, j])
    nodes = 0

    def recurse(pos, left, residual):
        nonlocal nodes
        nodes += 1
        if nodes > limit:
            raise RuntimeError('Borda exact search node limit: no certification, retry needed')
        if np.all(residual <= 0):
            return ()
        if np.any(upper[pos, left] < residual):
            return None
        found = recurse(pos + 1, left - 1, residual - a[:, pos])
        if found is not None:
            return (int(order[pos]), *found)
        return recurse(pos + 1, left, residual)

    return recurse(0, k, req), nodes


class Borda:
    def __init__(self, matrix):
        self.x = matrix
        self.n, self.d = matrix.shape
        self.sorted = np.sort(matrix, axis=0).T.copy()
        # Borda task points are (left insertion + right insertion - 1).
        self.points = np.stack([np.searchsorted(col, matrix[:, j], 'left') +
                                np.searchsorted(col, matrix[:, j], 'right') - 1
                                for j, col in enumerate(self.sorted)], axis=1)
        self.total = self.points.sum(axis=1)
        self.global_top = np.flatnonzero(self.total >= self.total.max() - 2 * self.d)
        self.next_top = int(np.sort(self.total)[-2])

    def rivals(self, i):
        top = self.global_top[self.global_top != i]
        # Baseline rank not enough to prune if the target is the only near-top row.
        if len(top) == 0 or self.total[i] > self.next_top:
            top = np.flatnonzero(self.total >= self.next_top - 2 * self.d)
            top = top[top != i]
        return top

    def problem(self, i, u):
        r = self.rivals(i)
        v = self.x[r]
        x = self.x[i]
        # Restore the old target's point at u after using a search with that row left in.
        gain = np.array([np.searchsorted(col, y, 'left') + np.searchsorted(col, y, 'right') - 1
                         for col, y in zip(self.sorted, u)]) - self.points[i] - (u > x)
        direct = (u > v).astype(np.int32) + (u >= v) - (x > v) - (x >= v)
        return (gain + direct).astype(np.int32), (self.total[r] - self.total[i]).astype(np.int32)

    def solve(self, i, u, weak=False):
        coef, gap = self.problem(i, u)
        base = -int(gap.max())
        if is_win(base, weak):
            return Answer(0, (), base, 'baseline')
        full = int((coef.sum(axis=1) - gap).min())
        if not is_win(full, weak):
            return Answer(None, tuple(active(self.x[i], u)), full, 'full_support_failure')
        pos = gap + (not weak) > 0
        a, req = coef[pos], gap[pos] + (not weak)
        if self.d <= 6:
            combos, mask = supports(self.d)
            j = np.flatnonzero(np.all(mask @ a.T >= req, axis=1))[0]
            chosen = combos[j]; proof = 'enumeration'; nodes = 0
        else:
            lo = max(prefix(row, v)[0] for row, v in zip(a, req))
            chosen = tuple(np.argsort(-a.sum(axis=0), kind='stable')[:lo]); nodes = 0
            if np.all(a[:, chosen].sum(axis=1) >= req):
                proof = 'rival_bound_closed'
            else:
                proof = 'integer_search'
                for k in range(lo, self.d + 1):
                    attempt, visited = search_fixed(a, req, k)
                    nodes += visited
                    if attempt is not None:
                        chosen = attempt
                        break
                else:
                    raise AssertionError('full support was feasible')
        chosen = tuple(sorted(chosen))
        margin = int((coef[:, chosen].sum(axis=1) - gap).min())
        assert is_win(margin, weak) and all(self.x[i, j] < u[j] for j in chosen)
        return Answer(len(chosen), chosen, margin, proof, nodes)


def baselines(x):
    b = Borda(x)
    return b, np.stack((x.sum(axis=1), med2(x), b.total), axis=1)


def rivals_and_ranks(values):
    n, rules = values.shape
    r, ranks, ties = (np.empty_like(values) for _ in range(3))
    for j in range(rules):
        col = values[:, j]
        s = np.sort(col)
        r[:, j] = s[-1]
        if s[-2] < s[-1]:
            r[col == s[-1], j] = s[-2]
        left = np.searchsorted(s, col, 'left')
        right = np.searchsorted(s, col, 'right')
        ranks[:, j] = n - right + 1
        ties[:, j] = right - left
    return r, ranks, ties


def max_cardinal(x, u, kr):
    """Independent direct maximum for the primary crossing diagnostic."""
    max_mean = x.sum() + np.cumsum(np.sort(u - x)[::-1])[np.asarray(kr) - 1]
    if len(x) <= 6:
        _, mask = supports(len(x))
        v = np.where(mask, u, x)
        d = len(x)
        s = np.sort(v, axis=1)
        m2 = s[:, (d - 1) // 2] + s[:, d // 2]
        sizes = mask.sum(axis=1)
        max_med = np.array([m2[sizes <= k].max() for k in kr])
    else:
        assert len(x) % 2
        a = np.unique(np.r_[x, u])
        existing = (x >= a[:, None]).sum(axis=1)
        eligible = (u >= a[:, None]).sum(axis=1) - existing
        max_med = np.array([2 * a[existing + np.minimum(k, eligible) >= len(x) // 2 + 1].max()
                            for k in kr])
    return max_mean, max_med