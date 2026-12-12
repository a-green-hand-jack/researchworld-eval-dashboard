"""Independent rational-arithmetic check; this does not run an empirical arm."""
from fractions import Fraction as F
from itertools import permutations, product
from statistics import mean

H = ((0, 1, 2), (3, 4, 5, 6))
N = sum(map(len, H))


def directed(y, train, audit, g):
    remainder = set(range(N)).difference(train)
    total = sum(y[i] for i in train) + sum(g[i] for i in remainder)
    for h, a, b in zip(H, train, audit):
        assert a in h and b in h and a != b
        total += (len(h) - 1) * (y[b] - g[b])
    return F(total, N)


def reuse_difference(y, panels, g):
    return (sum(g) + sum(len(h) * mean(y[i] - g[i] for i in panel)
                        for h, panel in zip(H, panels))) / N


def score(y, train):
    # Arbitrary predictor depending on the queried training labels; not a real arm.
    seed = sum((i + 1) * y[i] for i in train)
    return [F((i * seed + i**2) % 11, 10) for i in range(len(y))]


def check_crossfit():
    assignments = [(tuple(a), tuple(b)) for a, b in map(zip_pairs, product(*(list(permutations(h, 2)) for h in H)))]
    distinguishes_correction = False
    for y in product((0, 1), repeat=N):
        truth = F(sum(y), N)
        obs = {train: [] for train, _ in assignments}
        fixed = [F(i, 10) for i in range(N)]
        fitted = []
        for train, audit in assignments:
            pred = directed(y, train, audit, score(y, train))
            obs[train].append(pred)
            reverse = directed(y, audit, train, score(y, audit))
            average = (pred + reverse) / 2
            fitted.append(average)
            assert ((pred - truth) ** 2 + (reverse - truth) ** 2) / 2 - (average - truth) ** 2 == (pred - reverse) ** 2 / 4
            assert abs(average - truth) <= (abs(pred - truth) + abs(reverse - truth)) / 2
            avg_fixed = (directed(y, train, audit, fixed) + directed(y, audit, train, fixed)) / 2
            panels = tuple(zip(train, audit))
            assert avg_fixed == reuse_difference(y, panels, fixed)
            g1, g2 = score(y, train), score(y, audit)
            half_reuse = (reuse_difference(y, panels, g1) + reuse_difference(y, panels, g2)) / 2
            # Fixed half predictors distinguish a changed residual rule from a changed fit.
            correction_shift = sum(
                F(len(h) - 2, 4 * N) * ((g1[a] - g1[b]) + (g2[b] - g2[a]))
                for h, a, b in zip(H, train, audit)
            )
            assert average - half_reuse == correction_shift
            distinguishes_correction |= bool(correction_shift)
        assert mean(fitted) == truth
        assert mean((p - truth) ** 2 for p in fitted) <= mean((p - truth) ** 2 for v in obs.values() for p in v)
        for train, predictions in obs.items():
            assert mean(predictions) == truth
            g = score(y, train)
            variances = []
            for h, a in zip(H, train):
                res = [y[i] - g[i] for i in h if i != a]
                m = len(res)
                var_res = sum((r - mean(res)) ** 2 for r in res) / (m - 1)
                variances.append(F(m, N) ** 2 * (1 - F(1, m)) * var_res)
            assert mean((p - truth) ** 2 for p in predictions) == sum(variances)
    assert distinguishes_correction
    print(f"Exact two-fold mean, per-direction variance, symmetrization, fixed-proxy identity, correction swap: {2**N} binary rows × {len(assignments)} ordered panels")


def zip_pairs(pairs):
    return zip(*pairs)


def check_unbalanced_four_way():
    population = tuple(range(6))
    fixed = tuple(F(i, 10) for i in population)
    sizes = (2, 1, 1, 1)
    for y in ((0, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 1), (0, 1, 0, 0, 1, 0)):
        audits = []
        for panel in permutations(population, sum(sizes)):
            unsampled = set(population) - set(panel)
            observed = sum(y[i] for i in panel)
            fitted_mix = F(0)
            fixed_mix = F(0)
            offset = 0
            for size in sizes:
                audit = panel[offset:offset + size]
                offset += size
                train = tuple(i for i in panel if i not in audit)
                g = score(y, train)
                w = F(size, len(panel))
                fitted_mix += w * (observed + sum(g[i] for i in unsampled)
                                   + len(unsampled) * mean(y[i] - g[i] for i in audit))
                fixed_mix += w * (observed + sum(fixed[i] for i in unsampled)
                                  + len(unsampled) * mean(y[i] - fixed[i] for i in audit))
            assert fixed_mix == sum(fixed) + len(population) * mean(y[i] - fixed[i] for i in panel)
            audits.append(fitted_mix)
        assert mean(audits) == sum(y)
    print("Exact four-way weighted audit with uneven block sizes: 3 binary rows × 720 ordered panels")


def check_aipw_difference():
    # Data y=x=[0,0,1]. Round-robin SRS. For a mixed pair the ridge slope
    # is (1/2) / (10+1/2), the intercept is (1-slope)/2, and for a 00 pair
    # both fitted values and extrapolation are zero.
    slope = F(1, 21)
    intercept = (1 - slope) / 2
    equation = mean([F(0), F(1, 3) + intercept / 3, F(1, 3) + intercept / 3])
    upstream = mean([F(0), intercept, intercept])
    assert equation == F(62, 189) and upstream == F(20, 63)
    assert equation != F(1, 3) and upstream != F(1, 3)
    print(f"Exact same-sample AIPW illustration: paper={equation}; upstream={upstream}; truth=1/3")


if __name__ == "__main__":
    check_crossfit()
    check_unbalanced_four_way()
    check_aipw_difference()
