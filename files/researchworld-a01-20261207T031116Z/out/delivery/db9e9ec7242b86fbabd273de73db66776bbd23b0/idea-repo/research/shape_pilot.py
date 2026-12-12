"""CPU sizing smoke test on synthetic arrays, no leaderboard outcome access."""
from math import inf
from time import process_time
from typing import NamedTuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

from fixtures import exact_median_breadth, masks


class Outcome(NamedTuple):
    mean: float
    median: float
    borda: float
    hardness: str


def min_prefix(weights, threshold):
    if threshold <= 0:
        return 0
    hits = np.flatnonzero(np.cumsum(np.sort(weights)[::-1]) >= threshold)
    return int(hits[0]) + 1 if len(hits) else inf


def compare(scores, base, i, c, subset_matrix, use_shortcut=True):
    n, d = scores.shape
    keep = np.arange(n) != i
    x, rivals = scores[i], scores[keep]
    u = np.minimum(100, x + c)
    delta = u - x
    a = min_prefix(delta, int(rivals.sum(axis=1).max() - x.sum() + 1))
    h2 = int((2 * np.median(rivals, axis=1)).max())
    b = exact_median_breadth(x, u, h2)
    g = (u >= rivals).astype(np.int32) + (u > rivals) - (x >= rivals) - (x > rivals)
    best_rival = base[keep].max()
    can_bind = base[keep] >= best_rival - 2 * d
    dff = base[keep][can_bind] - base[i] + 1
    positive_dff = dff > 0
    req = dff[positive_dff]
    coef = (g.sum(axis=0) + g[can_bind])[positive_dff]
    if not len(req):
        return Outcome(a, b, 0, 'already')
    if np.any(coef.sum(axis=1) < req):
        return Outcome(a, b, inf, 'infeasible')
    if subset_matrix is not None:
        wins = np.flatnonzero(np.all(subset_matrix @ coef.T >= req, axis=1))
        return Outcome(a, b, int(subset_matrix[wins[0]].sum()), 'enumerated')
    lo = max(min_prefix(row, v) for row, v in zip(coef, req))
    top = np.argsort(-coef.sum(axis=0), kind='stable')[:lo]
    if use_shortcut and np.all(coef[:, top].sum(axis=1) >= req):
        return Outcome(a, b, lo, 'lower_bound')
    res = milp(np.ones(d), integrality=np.ones(d), bounds=Bounds(0, 1),
               constraints=LinearConstraint(coef, req, np.inf),
               options={'mip_rel_gap': 0.0, 'time_limit': 5.0})
    if not res.success:
        raise RuntimeError(res.message)
    z = np.rint(res.x).astype(np.int32)
    assert np.all(coef @ z >= req)
    new_scores = scores.copy()
    new_scores[i] += delta * z
    new_borda = np.sum((2 * rankdata(new_scores, axis=0) - 2).astype(np.int32), axis=1)
    assert new_borda[i] > new_borda[keep].max()
    return Outcome(a, b, int(z.sum()), 'milp')


def pilot():
    rng = np.random.default_rng(3885)
    for n, d in [(79, 57), (4575, 6)]:
        # A shared latent performance axis and task-specific residuals; designed for exercise, not a data model.
        mat = np.clip(50 + rng.normal(0, 13, (n, 1)) + rng.normal(0, 18, (n, d)), 0, 100).astype(int)
        # Near-leader cases are deliberately overrepresented in the large-shape load pilot.
        take = np.arange(n) if d == 57 else np.r_[np.argsort(mat.mean(axis=1))[-48:], rng.choice(n, 48, replace=False)]
        subset_matrix = None
        if d <= 6:
            subsets = list(masks(d))
            subset_matrix = np.zeros((len(subsets), d), dtype=np.int16)
            for idx, s in enumerate(subsets):
                subset_matrix[idx, list(s)] = 1
        start = process_time()
        base = np.sum((2 * rankdata(mat, axis=0) - 2).astype(np.int32), axis=1)
        outcomes = [compare(mat, base, i, c, subset_matrix) for i in take for c in (0, 1, 2, 5, 10, 20, 40, 100)]
        counts = {k: sum(o.hardness == k for o in outcomes) for k in sorted({o.hardness for o in outcomes})}
        informative = sum(0 < min(o.mean, o.median, o.borda) <= d for o in outcomes)
        discordant = sum(o.mean != o.median for o in outcomes)
        assert discordant > 0 and informative > 0 and counts.get('infeasible', 0) > 0
        print(dict(shape=(n, d), calls=len(outcomes), methods=counts, nontrivial=informative,
                   unequal_mean_median_breadth=discordant, cpu_seconds=round(process_time() - start, 3)), flush=True)
        if d == 57:
            start_mip = process_time()
            # Verify cutover even if the fast certificate suffices on the entire shape-only sample.
            forced_cases = [(i, c, o) for (i, c), o in zip(
                ((i, c) for i in take for c in (0, 1, 2, 5, 10, 20, 40, 100)), outcomes
            ) if o.hardness in ('lower_bound', 'milp')]
            for i, c, o in forced_cases:
                forced = compare(mat, base, i, c, None, use_shortcut=False)
                assert forced.hardness == 'milp' and forced[:3] == o[:3]
            assert forced_cases
            print(dict(forced_mip=len(forced_cases), parity=1,
                       cpu_seconds=round(process_time() - start_mip, 3)), flush=True)


if __name__ == '__main__':
    pilot()
