"""Case and episode scoring, paired-cluster inference, fixed-coverage ranking."""

from math import comb

import numpy as np
from numba import njit
from scipy.stats import beta

from audit.config import EPS


def signed_reason(phi):
    """Zero = no reason; otherwise signed 1-based index; invalid tracked separately."""
    finite = np.isfinite(phi).all(axis=-1)
    safe = np.nan_to_num(phi, nan=0., posinf=0., neginf=0.)
    arg = np.argmax(np.abs(safe), axis=-1, keepdims=True)
    val = np.take_along_axis(safe, arg, axis=-1)[..., 0]
    return np.where(finite & (np.abs(val) > EPS), (arg[..., 0] + 1) * np.sign(val), 0).astype(np.int16)


def exact_info(truth):
    a = np.abs(truth)
    order = np.sort(a, axis=-1)
    hi = order[:, -1]
    accept = (a > EPS) & (hi[:, None] - a <= EPS)
    n = accept.sum(axis=1)
    s = np.where(n == 0, 'null', np.where(n == 1, 'unique', 'tied'))
    return dict(maxabs=hi, gap=hi - order[:, -2], l1=a.sum(axis=1), accept=accept, status=s)


def adjudicate(labels, truth, info):
    which = np.maximum(0, np.abs(labels) - 1)
    chosen = np.take_along_axis(truth, which, axis=-1)
    acceptable = np.take_along_axis(info['accept'], which, axis=-1)
    displayed = labels != 0
    correct = displayed & acceptable & (np.sign(chosen) == np.sign(labels))
    wrong = displayed & ~correct
    regret = np.where(displayed & (info['status'][:, None] != 'null'),
                      info['maxabs'][:, None] - np.sign(labels) * chosen, np.nan)
    return displayed, correct, wrong, regret


def scores(a, b, m):
    """Margin, binary signed agreement, and worst-case margin on split coordinate box."""
    x = np.abs(m)
    amax = np.sort(x, axis=-1)
    radius = np.abs(a - b) / 2
    i = np.argmax(x, axis=-1, keepdims=True)
    lower = np.take_along_axis(x - radius, i, axis=-1)[..., 0]
    upper = x + radius
    np.put_along_axis(upper, i, -np.inf, axis=-1)
    ra, rb = signed_reason(a), signed_reason(b)
    return dict(margin=amax[..., -1] - amax[..., -2],
                split_agreement=((ra != 0) & (ra == rb)).astype(float),
                split_score=lower - np.max(upper, axis=-1))


def ratio_summary(num, den, weights):
    num, den = np.asarray(num), np.asarray(den)
    N, D = float(num.sum()), float(den.sum())
    bn, bd = weights @ num, weights @ den
    ratios = np.divide(bn, bd, out=np.full(len(weights), np.nan), where=bd > 0)
    return with_interval(N / D if D else None, N, D, int((den > 0).sum()), ratios)


def with_interval(point, num, den, n_cases, boot):
    good = np.isfinite(boot)
    if good.sum() >= .95 * len(boot):
        low, high = map(float, np.quantile(boot[good], [.025, .975]))
    else:
        low = high = None
    return dict(point=point, low=low, high=high, num=num, den=den, n_cases=n_cases,
                empty_boot=int((~good).sum()), reps=len(boot),
                degenerate=bool(low is not None and low == high), interval='paired cluster percentile 95%')


def clopper_pearson(num, den):
    num, den = int(num), int(den)
    assert 0 <= num <= den
    if den == 0:
        lo, hi = None, None
    else:
        lo = float(beta.ppf(.05, num, den - num + 1)) if num else 0.
        hi = float(beta.ppf(.95, num + 1, den - num)) if num < den else 1.
    return dict(point=num / den if den else None, low_95=lo, high_95=hi, num=num, den=den,
                interval='separate one-sided 95% Clopper-Pearson')


def repeat_pairs(labels, wrong, correct, full, truth):
    n, r = labels.shape
    pairs = np.full(n, comb(r, 2))
    agree, wrongagree = np.zeros(n, dtype=np.int64), np.zeros(n, dtype=np.int64)
    for i in range(n):
        for ok, out in [(labels[i] != 0, agree), (wrong[i], wrongagree)]:
            _, a = np.unique(labels[i, ok], return_counts=True)
            out[i] = np.sum(a * (a - 1) // 2)
    W, C = wrong.sum(axis=1), correct.sum(axis=1)
    valid = np.isfinite(full).all(axis=-1)
    nvalid = valid.sum(axis=1)
    e = np.where(valid[:, :, None], full - truth[:, None, :], 0.)
    ens = np.square(e).sum(axis=(1, 2))
    esum2 = np.square(e.sum(axis=1)).sum(axis=-1)
    vp = nvalid * (nvalid - 1) // 2
    cross = (esum2 - ens) / 2
    diff = np.maximum(0., nvalid * ens - esum2)
    cross[vp == 0], diff[vp == 0] = 0., 0.
    return dict(agree=agree, wrong_agree=wrongagree, pairs=pairs, both_wrong=W * (W - 1) // 2,
                faithful_wrong=W * C, cross_error_inner=cross, run_diff_sq=diff, valid_pairs=vp)


def signed_top3(full, truth):
    d = truth.shape[-1]
    torder = np.argsort(-np.abs(truth), axis=-1, kind='stable')[:, :3]
    aorder = np.argsort(-np.abs(full), axis=-1, kind='stable')[:, :, :3]
    codes = np.arange(1, d + 1)
    t = np.where(np.abs(truth) > EPS, np.sign(truth) * codes, 0)
    a = np.where(np.abs(full) > EPS, np.sign(full) * codes, 0)
    tref = np.take_along_axis(t, torder, axis=-1)
    app = np.take_along_axis(a, aorder, axis=-1)
    match = (tref[:, None, :, None] == app[:, :, None, :]) & (tref[:, None, :, None] != 0)
    den = (tref != 0).sum(axis=-1)
    return np.divide(match.any(axis=-1).sum(axis=-1), den[:, None],
                     out=np.full(full.shape[:2], np.nan), where=den[:, None] > 0)


@njit(cache=True)
def rank_counts(weights, cases, wrong, quotas):
    """Wrong counts among quotas in one fixed ranking; recalculate weighted ranks."""
    result = np.full((len(weights), len(quotas)), np.nan)
    for j in range(len(weights)):
        total, errors, i, used = 0, 0, 0, 0
        for qi in range(len(quotas)):
            k = quotas[qi]
            if k == 0:
                continue
            while i < len(cases) and total < k:
                remaining = weights[j, cases[i]] - used
                add = min(remaining, k - total)
                total += add
                errors += add * wrong[i]
                used += add
                if used == weights[j, cases[i]]:
                    i += 1
                    used = 0
            if total == k:
                result[j, qi] = errors
    return result


def rank_policy(score, display, wrong, tie_keys, weights, targets):
    n, r = display.shape
    available = np.flatnonzero(display.ravel())
    vals = score.ravel()[available]
    assert np.isfinite(vals).all()
    rank = available[np.lexsort((available, tie_keys.ravel()[available], -vals))]
    quotas = np.rint(np.array(targets) * (n * r)).astype(np.int64)
    case_keys, w = rank // r, wrong.ravel()[rank].astype(np.int64)
    rawboot = rank_counts(weights, case_keys, w, quotas)
    out = []
    for i, (target, k) in enumerate(zip(targets, quotas)):
        boot = rawboot[:, i] / k if k > 0 else rawboot[:, i]
        if 0 < k <= len(rank):
            errors = int(w[:k].sum())
            risk = with_interval(errors / int(k), errors, int(k), int(np.unique(case_keys[:k]).size), boot)
            achieved = k / (n * r)
        else:
            risk = with_interval(None, None, None, 0, boot)
            achieved = None
        out.append(dict(target=target, quota=int(k), achieved=achieved, risk=risk))
    return out, rawboot, rank
