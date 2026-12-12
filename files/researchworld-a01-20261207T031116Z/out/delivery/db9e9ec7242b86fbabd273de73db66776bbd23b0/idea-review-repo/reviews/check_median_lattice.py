"""Independent design check, not leaderboard data or the production solver."""
from fractions import Fraction
from itertools import combinations
from operator import ge, gt
from random import Random


def brute_force(x, u, h2, scale, wins):
    d = len(x)
    h = Fraction(h2, 2 * scale)
    for k in range(d + 1):
        for support in combinations(range(d), k):
            y = sorted(u[j] if j in support else x[j] for j in range(d))
            median = Fraction(y[(d - 1) // 2] + y[d // 2], 2 * scale)
            if wins(median, h):
                return k
    return None


def threshold_formula(x, u, h2, wins):
    d = len(x)
    r = d // 2
    if d % 2:
        p = max(0, r + 1 - sum(wins(2 * z, h2) for z in x))
        return p if p <= sum(not wins(2 * lo, h2) and wins(2 * hi, h2)
                             for lo, hi in zip(x, u)) else None
    candidates = []
    for a in set(x + u):
        b = h2 - a
        p = max(0, r + 1 - sum(z >= a for z in x))
        q = max(0, r - sum(wins(z, b) for z in x))
        A = {j for j, (lo, hi) in enumerate(zip(x, u)) if lo < a <= hi}
        B = {j for j, (lo, hi) in enumerate(zip(x, u)) if not wins(lo, b) and wins(hi, b)}
        if p <= len(A) and q <= len(B):
            candidates.append(max(p, q, p + q - len(A & B)))
    return min(candidates, default=None)


def main():
    rng = Random(191)
    s = 10**12
    n = 0
    for d in range(1, 9):
        for _ in range(75):
            # Lattice inputs and heterogeneous caps clustered near exact ties.
            x = [20 * (s // 2 + rng.randrange(-4, 5)) for _ in range(d)]
            u = [z + rng.randrange(10) for z in x]
            y = sorted(x)
            h2 = y[(d - 1) // 2] + y[d // 2] + rng.randrange(-6, 12)
            for wins in (gt, ge):
                assert brute_force(x, u, h2, 20 * s, wins) == threshold_formula(x, u, h2, wins), (x, u, h2, wins)
                n += 1
    print(f'{n} exact strict/weak odd/even median parity comparisons passed')


if __name__ == '__main__':
    main()
