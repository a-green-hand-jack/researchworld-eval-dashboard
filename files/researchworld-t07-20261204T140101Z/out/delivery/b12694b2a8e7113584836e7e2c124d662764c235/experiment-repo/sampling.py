"""Finite-population shared probability designs and their exact conditional risks."""
import numpy as np

POWERS = np.array([0., .25, .5, .75, 1.])
MODES = ('joint', 'score', 'prop')


def strata(difficulty, core, h):
    # The original item order breaks source-mean ties.
    assert len(np.unique(core)) == len(core)
    eligible = np.setdiff1d(np.arange(len(difficulty)), core, assume_unique=True)
    groups = np.array_split(eligible[np.argsort(difficulty[eligible], kind='stable')], h)
    if any(not len(g) for g in groups):
        raise ValueError('empty stratum')
    return groups


def allocate(sizes, a, q):
    """Greedy exact bounded optimum of sum_h W_h² q_h / count_h."""
    sizes = np.asarray(sizes)
    count = np.minimum(2, sizes)
    wq = (sizes / sizes.sum())**2 * q
    if not count.sum() <= a <= sizes.sum():
        raise ValueError('infeasible allocation')
    for _ in range(a-count.sum()):
        benefit = np.where(count < sizes, wq / (count * (count+1)), -np.inf)
        count[np.argmax(benefit)] += 1
    return count


def counts_for(sizes, a, va, vg, den, mode):
    ratio_a, ratio_g = va / den[0], vg / den[1]
    q = np.ones(len(sizes))
    if mode == 'joint':
        q = .25 + .75*(ratio_a + ratio_g)/2
    elif mode == 'score':
        q = .25 + .75*ratio_a
    elif mode != 'prop':
        raise ValueError(mode)
    return allocate(sizes, a, q)


def coefficients(sizes, count, n):
    return (sizes/n)**2*(1/count-1/sizes)


def pair_indices(totals, n, fallback=False):
    """Exact integer truth near pairs: 0 < abs(gap) <= 1/50."""
    ii, jj = np.triu_indices(len(totals), k=1)
    gap = np.abs(totals[ii].astype(np.int64) - totals[jj].astype(np.int64))
    ok = (gap > 0) & (gap*50 <= n)
    nears = int(ok.sum())
    used_fallback = fallback and nears < 12
    if used_fallback:
        ok = gap > 0
    return ii[ok], jj[ok], nears, int((gap == 0).sum()), used_fallback


def stratum_cov(x):
    if x.shape[1] == 1:
        return np.zeros((len(x), len(x)))
    z = x - x.mean(axis=1, keepdims=True)
    return (z @ z.T) / (x.shape[1]-1)


def replay_moments(source_val, imputed, bins, targets):
    """Weighted sum (not average) of per-row and per-pair proxy variances."""
    ii, jj = targets
    result = np.zeros((len(POWERS), 2, len(bins)))
    for h, u in enumerate(bins):
        y = source_val[:, u].astype(np.float64)
        p = imputed[:, u]
        for j, lam in enumerate(POWERS):
            cov = stratum_cov(y-lam*p)
            v = np.diag(cov)
            result[j, 0, h] = v.sum()
            result[j, 1, h] = np.maximum(0., v[ii] + v[jj] - 2*cov[ii, jj]).sum()
    return result


def learn_design(sizes, a, n, moments, lam_index=None):
    den = np.maximum(1.e-12, moments[0].mean(axis=1))
    obj = []
    for va, vg in moments:
        counts = counts_for(sizes, a, va, vg, den, 'joint')
        obj.append(float(coefficients(sizes, counts, n) @ ((va / den[0] + vg / den[1]) / 2)))
    j = int(np.argmin(obj)) if lam_index is None else int(lam_index)
    return j, {k: counts_for(sizes, a, *moments[j], den, k) for k in MODES}, obj


def estimate(core_y, imputed_total_u, draw_y, draw_p, sizes, counts, multiplier, n):
    """Raw generalized difference estimate; the signed correction is not scaled."""
    y, p = np.asarray(draw_y), np.asarray(draw_p)
    boundary = np.r_[0, np.cumsum(counts)]
    estimate = (core_y.sum(axis=-1) + multiplier * imputed_total_u) / n
    for h, nh in enumerate(sizes):
        subset = slice(boundary[h], boundary[h+1])
        estimate = estimate + (nh / n) * (y[..., subset] - multiplier * p[..., subset]).mean(axis=-1)
    return estimate


def independent_sample(groups, counts, m, gen):
    """Independent uniform ordered without-replacement samples for every row."""
    samples = []
    for u, a in zip(groups, counts):
        pos = np.empty((m, a), dtype=np.int64)
        for j in range(a):
            p = gen.integers(len(u), size=m)
            bad = (p[:, None] == pos[:, :j]).any(axis=1)
            while bad.any():
                p[bad] = gen.integers(len(u), size=bad.sum())
                bad = (p[:, None] == pos[:, :j]).any(axis=1)
            pos[:, j] = p
        samples.append(u[pos])
    return np.concatenate(samples, axis=1)


def analytic_variances(y, p, bins, count, multiplier, ii, jj):
    """Authorized post-prediction scorer: conditional variances in unit²."""
    sizes = np.array([len(u) for u in bins])
    vs = np.zeros(len(y))
    cov_pair = np.zeros(len(ii))
    for coeff, u in zip(coefficients(sizes, count, y.shape[1]), bins):
        cov = coeff * stratum_cov(y[:, u] - multiplier*p[:, u])
        vs += np.diag(cov)
        cov_pair += cov[ii, jj]
    vg_independent = vs[ii] + vs[jj]
    return vs, np.maximum(0., vg_independent - 2*cov_pair), vg_independent, cov_pair
