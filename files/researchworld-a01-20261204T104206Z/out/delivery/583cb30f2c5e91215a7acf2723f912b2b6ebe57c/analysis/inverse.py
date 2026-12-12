"""Mean/median additive inverse frontiers and exact ordering intervals on the cap lattice."""
from __future__ import annotations

import numpy as np

from .solvers import solve, supports, twice_median


def inverse(board, rule, p, q, fixed_rival=None):
    x = board.x[p]
    m = len(x)
    rival = board.best_rival[rule][p] if fixed_rival is None else fixed_rival
    y = int(board.base[rule][rival])
    need = y + 1
    if board.base[rule][p] >= need:
        return np.zeros(m + 1, dtype=np.int64)
    if rule == 'median' and m % 2:
        t = y // 2
        s = (m + 1)//2 - int((x > t).sum())
        a = int(np.sort(t - x[x <= t])[s - 1]) + 1 if t < q else q + 1
        out = np.full(m + 1, q + 1, dtype=np.int64)
        out[s:] = a
        return out
    budgets = np.arange(m + 1)
    if rule == 'mean':
        d = need - int(board.base[rule][p])
        h = np.sort(q - x)[::-1]

        def feasible(cap):
            return np.r_[False, np.minimum(cap[1:, None], h).cumsum(axis=1).diagonal() >= d]
    elif m <= 8:
        masks, sizes = supports(m)

        def feasible(cap):
            u = np.minimum(q, x + cap[:, None])
            changed = np.where(masks[None, :, :], u[:, None, :], x)
            return np.any((twice_median(changed) >= need) & (sizes <= budgets[:, None]), axis=1)
    else:
        raise ValueError('large-even inverse not used by the two shipped full-board comparisons')
    lo, hi = np.zeros(m + 1, dtype=np.int64), np.full(m + 1, q + 1, dtype=np.int64)
    while np.any(lo < hi):
        mid = (lo + hi) // 2
        yes = (mid <= q) & feasible(mid)
        hi = np.where(yes, mid, hi)
        lo = np.where(yes, lo, mid + 1)
        # When some budgets have finished, their midpoint equals their exact solution,
        # or q+1 for unreachable; keep q+1 as the sentinel.
        lo = np.minimum(lo, hi)
    return lo


def check_inverse(board, p, q, rule, a, fixed_rival=None):
    """Check the boundary of every budget by replaying the direct solver on each side."""
    if np.any(a[1:] > a[:-1]) or np.any((a < 0) | (a > q + 1)):
        raise AssertionError('inverse budget monotonicity/domain failed')
    x = board.x[p]
    for v in np.unique(a):
        for endpoint in {max(0, v - 1), min(v, q)}:
            got = solve(board, rule, p, np.minimum(q, x + endpoint), fixed_rival=fixed_rival).k
            expect = np.flatnonzero(a <= endpoint)
            want = int(expect[0]) if len(expect) else None
            if got != want:
                raise AssertionError(f'inverse disagreement {rule} {p=} {endpoint=} {got=} {want=}')


def intervals(a, b, q):
    starts = sorted({0, *(int(t) for t in a if t <= q), *(int(t) for t in b if t <= q)})
    for left, right in zip(starts, [s - 1 for s in starts[1:]] + [q]):
        k = [np.flatnonzero(c <= left) for c in (a, b)]
        yield {'lo': left, 'hi': right, 'k_mean': int(k[0][0]) if len(k[0]) else None,
               'k_median': int(k[1][0]) if len(k[1]) else None}


def flags(steps, limit, board, p, q, fixed_rival=None):
    witnesses = {}
    for step in steps:
        lo, a, b = step['lo'], step['k_mean'], step['k_median']
        if lo > limit:
            break
        key = ('mean_only' if b is None and a is not None else
               'median_only' if a is None and b is not None else
               'mean_finite_better' if a is not None and b is not None and a < b else
               'median_finite_better' if a is not None and b is not None and b < a else None)
        if key is None or key in witnesses:
            continue
        u = np.minimum(q, board.x[p] + lo)
        w = dict(cap_ticks=lo, k_mean=a, k_median=b)
        for rule, k in [('mean', a), ('median', b)]:
            case = solve(board, rule, p, u, fixed_rival=fixed_rival)
            if case.k != k:
                raise AssertionError('inverse interval witness mismatch')
            w[f'{rule}_support'] = sorted(case.support.tolist()) if k is not None else None
            w[f'{rule}_margin'] = case.margin
        witnesses[key] = w
    ans = {k: k in witnesses for k in ('mean_only', 'median_only', 'mean_finite_better', 'median_finite_better')}
    ans['mean_better'] = ans['mean_only'] or ans['mean_finite_better']
    ans['median_better'] = ans['median_only'] or ans['median_finite_better']
    ans['reversal'] = ans['mean_better'] and ans['median_better']
    ans['both_finite_reversal'] = ans['mean_finite_better'] and ans['median_finite_better']
    ans['witnesses'] = witnesses
    return ans


def entrant(board, p, q, fixed_rival=None):
    arrays = [inverse(board, rule, p, q, fixed_rival) for rule in ('mean', 'median')]
    for rule, a in zip(('mean', 'median'), arrays):
        check_inverse(board, p, q, rule, a, fixed_rival)
    steps = list(intervals(*arrays, q))
    summary = {f'0_{points}': flags(steps, q * points // 100, board, p, q, fixed_rival) for points in (20, 100)}
    ret = {rule: [int(v) if v <= q else None for v in a] for rule, a in zip(('mean', 'median'), arrays)}
    ret['steps'] = steps
    ret['domains'] = summary
    ret['odd_median_pivotal'] = None
    if board.m % 2:
        rival = board.best_rival['median'][p] if fixed_rival is None else fixed_rival
        t = int(board.base['median'][rival]) // 2
        s = (board.m + 1)//2 - int((board.x[p] > t).sum())
        shortfall = int(np.sort(t - board.x[p][board.x[p] <= t])[s - 1]) if s > 0 else None
        mean_rival = board.best_rival['mean'][p] if fixed_rival is None else fixed_rival
        d = int(board.base['mean'][mean_rival] - board.base['mean'][p])
        ret['odd_median_pivotal'] = {'s': max(0, s), 'rival_median_ticks': t, 'pivotal_shortfall_ticks': shortfall,
                                   'mean_total_gap_ticks': d,
                                   'sufficient_unclipped_inequality': s > 0 and d > 0 and
                                   d < board.m * shortfall and s * shortfall < d}
    return ret
