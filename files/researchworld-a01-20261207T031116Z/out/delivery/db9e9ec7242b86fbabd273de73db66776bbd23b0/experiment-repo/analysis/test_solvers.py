"""Independent exhaustive references with exact ties; no board outcomes."""
import itertools
from fractions import Fraction

import numpy as np
from scipy.stats import rankdata

from solvers import Borda, mean, median, search_fixed
from source import integer_matrix


def stat(x):
    sx = sorted(x)
    return int(sum(x)), int(sx[(len(x)-1)//2] + sx[len(x)//2])


def rank_total(x):
    # scipy's average ranks are integers or exact multiples of one half.
    return (2 * rankdata(x, axis=0, method='average') - 2).astype(np.int64).sum(axis=1)


def run():
    rng = np.random.default_rng(271822)
    scalar = reference = search = 0
    assert integer_matrix(((Fraction(1, 4), Fraction(3, 4)),), 2).tolist() == [[0, 2]]
    for d in range(1, 10):
        masks = [s for k in range(d+1) for s in itertools.combinations(range(d), k)]
        for trial in range(100):
            x = rng.integers(-10, 11, d)
            u = x + rng.integers(0, 8, d)
            candidates = []
            for s in masks:
                y = x.copy(); y[list(s)] = u[list(s)]; candidates.append(stat(y))
            for weak in (False, True):
                for j, solver in enumerate((mean, median)):
                    threshold = int(rng.integers(-7, 8) * (d if j == 0 else 2))
                    ref = next((len(s) for s, r in zip(masks, candidates) if r[j] - threshold >= (not weak)), None)
                    a = solver(x, u, threshold, weak)
                    y = x.copy(); y[list(a.support)] = u[list(a.support)]
                    assert a.k == ref and a.margin == stat(y)[j] - threshold
                    scalar += 1
    for d in (2, 5, 6, 7):
        subsets = [s for k in range(d+1) for s in itertools.combinations(range(d), k)]
        for _ in range(100):
            n = int(rng.integers(3, 10))
            x = rng.integers(0, 11, (n, d)); i = int(rng.integers(n))
            u = np.minimum(10, x[i] + rng.integers(0, 5, d))
            new = np.tile(x, (len(subsets), 1, 1))
            for m, s in enumerate(subsets):
                new[m, i, list(s)] = u[list(s)]
            rank = (2 * rankdata(new, axis=1, method='average') - 2).astype(np.int64).sum(axis=2)
            margins = rank[:, i] - np.delete(rank, i, axis=1).max(axis=1)
            b = Borda(x)
            assert np.array_equal(b.total, rank_total(x))
            for weak in (False, True):
                ref = next((len(s) for s, m in zip(subsets, margins) if m >= (not weak)), None)
                a = b.solve(i, u, weak)
                assert a.k == ref and a.margin == margins[subsets.index(a.support)]
                reference += 1
    # Exercise exact search independently of whether real boards require the fallback.
    for _ in range(300):
        d = int(rng.integers(2, 9)); n = int(rng.integers(2, 7))
        a = rng.integers(0, 12, (n, d), dtype=np.int32)
        req = rng.integers(1, 20, n, dtype=np.int32)
        for k in range(d+1):
            ref = any(np.all(a[:, z].sum(axis=1) >= req) for z in itertools.combinations(range(d), k))
            w, nodes = search_fixed(a, req, k)
            assert (w is not None) == ref and nodes > 0
            if w is not None:
                assert len(w) <= k and np.all(a[:, w].sum(axis=1) >= req)
            search += 1
    print(dict(cardinal_exhaustive=scalar, borda_exhaustive=reference, integer_search_exhaustive=search))


if __name__ == '__main__':
    run()
