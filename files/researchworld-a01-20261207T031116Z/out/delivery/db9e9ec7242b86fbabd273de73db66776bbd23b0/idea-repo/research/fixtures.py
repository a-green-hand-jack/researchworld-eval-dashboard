"""Independent small synthetic checks for design v1.1, not empirical paper data."""
from fractions import Fraction
from itertools import combinations
from math import comb, inf
from random import Random


def masks(d):
    for k in range(d + 1):
        yield from combinations(range(d), k)


def replace(x, u, s):
    v = list(x)
    for j in s:
        v[j] = u[j]
    return v


def twice_median(x):
    y = sorted(x)
    return y[(len(y) - 1) // 2] + y[len(y) // 2]


def exact_median_breadth(x, u, twice_h):
    d = len(x)
    r = d // 2
    if d % 2:
        p = max(0, r + 1 - sum(2 * v > twice_h for v in x))
        return p if p <= sum(2 * v <= twice_h < 2 * w for v, w in zip(x, u)) else inf
    best = inf
    for a in set(x) | set(u):
        b = twice_h - a
        p = max(0, r + 1 - sum(v >= a for v in x))
        q = max(0, r - sum(v > b for v in x))
        a_set = {i for i, (v, w) in enumerate(zip(x, u)) if v < a <= w}
        b_set = {i for i, (v, w) in enumerate(zip(x, u)) if v <= b < w}
        if p <= len(a_set) and q <= len(b_set):
            best = min(best, max(p, q, p + q - len(a_set & b_set)))
    return best


def borda(rows):
    # Independent full ranks; doubled midrank points, without a pairwise objective.
    ranks = [0] * len(rows)
    for col in zip(*rows):
        ix = sorted(range(len(col)), key=col.__getitem__)
        j = 0
        while j < len(ix):
            k = j + 1
            while k < len(ix) and col[ix[k]] == col[ix[j]]:
                k += 1
            for i in ix[j:k]:
                ranks[i] += j + k - 1
            j = k
    return ranks


def borda_updates(rows, u):
    def pts(i, j):
        return int(i >= j) + int(i > j)

    x, *others = rows
    q = [[pts(hi, v) - pts(lo, v) for lo, hi, v in zip(x, u, rival)] for rival in others]
    summed = tuple(map(sum, zip(*q)))
    return q, [[a + b for a, b in zip(summed, r)] for r in q]


def numeric_contract_checks():
    s = 10**12

    def score_units(raw, *, oll=False, scale=s):
        # In this fixture HELM tokens are strings; the OLL path is a persisted Python binary64 float.
        return round(Fraction(raw) * scale / (100 if oll else 1))

    low = score_units('0.1')
    cap = 20 * s // 100
    highest_rival = score_units('0.3', oll=False)
    endpoint = low + cap
    assert 0.1 + 0.2 > 0.3  # unsafe reference: spurious strict win
    assert endpoint == highest_rival
    assert score_units(30.0, oll=True) == highest_rival
    assert score_units('0.0000000000005') == 0
    assert score_units('0.0000000000015') == 2
    assert not endpoint > highest_rival
    assert endpoint >= highest_rival
    for scale, expected in [(s, [1, 1, 4]), (10**9, [2, 2, 2])]:
        entries = [[score_units(v, scale=scale)] for v in ('0.3', '0.3', '0.300000000002')]
        assert borda(entries) == expected
    for q in (Fraction(1, 20), Fraction(1, 10), Fraction(1, 4)):
        shared_numerator = 20 * low + int(20 * q) * (s - low)
        assert Fraction(shared_numerator, 20 * s) == Fraction(low, s) + q * (1 - Fraction(low, s))
    print('exact strict/co-first boundary, half-even rounding, coherent midranks, and fractional headroom verified')

    x = [0, 40, 100, 150, 170]  # 0.5-point integer ticks
    rival = [0, 56, 106, 132, 174]
    for c, expected in [(4, (False, False)), (6, (False, False)), (7, (False, True)),
                        (8, (False, True)), (10, (True, True))]:
        u = [min(200, v + c) for v in x]
        candidates = [replace(x, u, a) for a in masks(len(x)) if len(a) <= 1]
        obs = (any(sum(v) > sum(rival) for v in candidates),
               any(twice_median(v) > twice_median(rival) for v in candidates))
        assert obs == expected
    print('equal grid endpoint decisions can conceal strict between-cap discordance')

    x = [15, 28, 42, 49, 52, 57, 90]
    u = [15, 46, 58, 58, 62, 62, 100]
    h2, a, p, d = 108, 3, 2, len(x)
    for k in range(d + 1):
        exact_count = sum(twice_median(replace(x, u, support)) > h2
                          for support in combinations(range(d), k))
        tail_count = sum(comb(a, j) * comb(d-a, k-j) for j in range(p, a+1)
                         if 0 <= k-j <= d-a)
        assert exact_count == tail_count
    print('odd median random-support hypergeometric tail matches every brute-force breadth')


def checks():
    numeric_contract_checks()
    rng = Random(3972908)
    cases = 0
    for d in range(1, 9):
        subsets = tuple(masks(d))
        for _ in range(125):
            x = [rng.randrange(6) for _ in range(d)]
            u = [min(5, a + rng.randrange(4)) for a in x]
            h2 = rng.randrange(11)
            truth = next((len(s) for s in subsets if twice_median(replace(x, u, s)) > h2), inf)
            assert truth == exact_median_breadth(x, u, h2), (x, u, h2, truth)
            cases += 1
    print('exhaustive median parity on', cases, 'synthetic integer score vectors')
    switch = None
    cases = 0
    for d in range(1, 7):
        for _ in range(125):
            rows = [[rng.randrange(11) for _ in range(d)] for _ in range(4)]
            cap = rng.randrange(1, 6)
            u = [min(10, a + cap) for a in rows[0]]
            base = borda(rows)
            _, coeff = borda_updates(rows, u)
            for s in masks(d):
                obs = borda([replace(rows[0], u, s), *rows[1:]])
                for j, row in enumerate(coeff, start=1):
                    assert obs[0] - obs[j] == base[0] - base[j] + sum(row[t] for t in s)
                if switch is None and base[1] > max(base[2:]) and obs[2] >= obs[0] > obs[1] and obs[2] > max(obs[1], obs[3]):
                    switch = (rows, cap, s, base, obs)
            cases += 1
    assert switch is not None
    print('all subset margins agree on', cases, 'synthetic Borda profiles')
    print('a changed Borda blocking rival:', switch)
    x = [20, 40, 50, 70, 85]
    h2 = 110
    for k, c, expected in [(5, 4, (True, False)), (1, 8, (False, True))]:
        u = [min(100, a + c) for a in x]
        fits = [replace(x, u, s) for s in masks(len(x)) if len(s) <= k]
        obs = (any(sum(v) > 275 for v in fits), any(twice_median(v) > h2 for v in fits))
        assert obs == expected
    print('same-target mean-only and median-only crossover, with fixed flat rival, verified')
    for x, h2, expected in [([10, 30, 50, 75, 85], 110, (False, True)), ([15, 50, 50, 50, 85], 103, (True, False))]:
        assert sum(x) == 5 * twice_median(x) / 2
        u = [min(100, a + 10) for a in x]
        fits = [replace(x, u, s) for s in masks(len(x)) if len(s) <= 1]
        obs = (any(2 * sum(v) > 5 * h2 for v in fits), any(twice_median(v) > h2 for v in fits))
        assert obs == expected
    print('equal initial mean/median gaps do not eliminate either direction')


if __name__ == '__main__':
    checks()
