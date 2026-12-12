"""Whole-case estimands, cohort resampling, exact independent-replicate fallback."""
from collections import Counter
from itertools import combinations

import numpy as np
from scipy.stats import beta

from data import seed


BOOT = 4000
EVAL = tuple(range(8, 16))


def cp(k, n, alpha=.05):
    n, k = int(n), int(k)
    if n == 0:
        return np.nan, np.nan, np.nan
    assert 0 <= k <= n
    return k/n, (0. if k == 0 else float(beta.ppf(alpha/2, k, n-k+1))), \
        (1. if k == n else float(beta.ppf(1-alpha/2, k+1, n-k)))


def decision(lo, hi, threshold):
    if hi <= threshold:
        return 'reliable'
    if lo > threshold:
        return 'unreliable'
    return 'unresolved'


def useful(cov, risk):
    if cov[1] >= .50 and risk[2] <= .10:
        return 'useful'
    if cov[2] < .50 or risk[1] > .10:
        return 'misses_target'
    return 'not_demonstrated'


def resamples(n, dataset, comparisons_key, reps=BOOT):
    # Reused within a comparison; rows are multinomial counts of independent cases.
    return np.random.default_rng(seed('case-bootstrap-v1', dataset, str(comparisons_key))).multinomial(
        n, np.full(n, 1/n), size=reps).astype(np.float64)


def good_support(num, den):
    return np.sum(den > 0) >= 20 and np.sum(num > 0) >= 5 and np.sum(den > num) >= 5


def ratio(num, den):
    return float(np.sum(num)/np.sum(den)) if np.sum(den) else np.nan


def _boot_ratio(num, den, bs):
    n, d = bs @ num, bs @ den
    out = np.full(len(d), np.nan)
    np.divide(n, d, out=out, where=d > 0)
    return out


def interval(num, den, bs, k, n):
    """Point estimate uses repeats; fallback limits explicitly use first rep/pair."""
    pt = ratio(num, den)
    if not np.isfinite(pt):
        return (pt, np.nan, np.nan), 'undefined_no_denominator'
    if good_support(num, den) and (np.ptp(num) > 0 or np.ptp(den) > 0):
        vals = _boot_ratio(num, den, bs)
        if np.all(np.isfinite(vals)) and np.ptp(vals) > 1e-14:
            return (pt, *np.quantile(vals, [.025,.975])), 'paired_case_bootstrap'
    if n:
        v, lo, hi = cp(k,n)
        return (pt, lo, hi), 'independent_replicate_cp_fallback'
    return (pt, np.nan, np.nan), 'insufficient_replicate_support'


def difference(a, b, c, d, bs, k1, n1, k2, n2):
    """Ratio A minus ratio B, or exact simultaneous marginal difference fallback."""
    point = ratio(a,b)-ratio(c,d)
    if not np.isfinite(point):
        return (point, np.nan, np.nan), 'undefined_no_denominator'
    if good_support(a,b) and good_support(c,d):
        vals = _boot_ratio(a,b,bs)-_boot_ratio(c,d,bs)
        if np.all(np.isfinite(vals)) and np.ptp(vals) > 1e-14 and np.sum((a != c) | (b != d)) >= 5:
            return (point, *np.quantile(vals,[.025,.975])), 'paired_case_bootstrap'
    _, alo, ahi = cp(k1,n1,alpha=.025)
    _, clo, chi = cp(k2,n2,alpha=.025)
    if n1 and n2:
        return (point, alo-chi, ahi-clo), 'independent_replicate_simultaneous_cp_fallback'
    return (point, np.nan, np.nan), 'insufficient_replicate_support'


def fields(name, triplet, method=None):
    v, low, high = triplet
    out = {name: v, name+'_lo': low, name+'_hi': high}
    if method is not None:
        out[name+'_interval'] = method
    return out


def counts(a):
    return np.asarray(a, dtype=np.int64).sum()


def array(a, n, b=8):
    return np.asarray(a).reshape(n,b)


def matrix(a, col, n, b=8):
    return a[col].fillna(False).to_numpy(dtype=bool).reshape(n,b)


def bstats(x):
    return x.mean(axis=1), int(x[:,0].sum())


def mode(v):
    cc = Counter(tuple(elt) for elt in v if elt is not None)
    if not cc:
        return None, False, 0
    winners = [k for k, n in cc.items() if n == max(cc.values())]
    return min(winners), len(winners)>1, sum(cc.values())


def pair_events(signed, wrong):
    masks = np.zeros((len(signed), 2), dtype=bool)
    ac, aw = 0, 0
    paircases = list(combinations(range(len(signed)),2))
    for a,b in paircases:
        agrees = signed[a] is not None and signed[b] is not None and np.array_equal(signed[a],signed[b])
        if agrees:
            assert wrong[a] == wrong[b]
            ac += 1
            aw += int(wrong[a])
        if a == 0 and b == 1:
            masks[0] = [agrees, agrees and wrong[a]]
    return ac / len(paircases), aw / len(paircases), *masks[0]
