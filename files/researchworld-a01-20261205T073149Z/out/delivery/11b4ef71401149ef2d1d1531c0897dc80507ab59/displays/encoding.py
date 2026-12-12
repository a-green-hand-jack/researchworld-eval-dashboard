"""Exact display reductions; optimization and budget-success flags come from analysis.

Matrix functions expect matched target rows in a single verified order, with no
missing or duplicate IDs and no rule-specific deletion. IO adapters must check
these preconditions against the authoritative per-case source.
"""

from __future__ import annotations

import numpy as np


OUTCOMES = ('Both', 'Mean only', 'Median only', 'Neither')
BUDGETS_PP_PER_TASK = (0.25, 0.5, 1, 2.5, 5, 10, np.inf)


def outcome_codes(mean_pass, median_pass):
    """Combine two authoritative Boolean flags without interpreting a missing flag."""
    mean_pass, median_pass = np.asarray(mean_pass), np.asarray(median_pass)
    if mean_pass.dtype.kind != 'b' or median_pass.dtype.kind != 'b':
        raise ValueError('Success flags must be Boolean (not missing or numeric).')
    if mean_pass.shape != median_pass.shape or not mean_pass.ndim:
        raise ValueError('Pass matrices must be paired and have a target axis.')
    return (~median_pass).astype(np.uint8) + 2 * (~mean_pass).astype(np.uint8)


def _codes(values):
    a = np.asarray(values)
    if a.dtype.kind not in 'iu' or np.any((a < 0) | (a >= len(OUTCOMES))):
        raise ValueError('Not valid four-way outcomes.')
    return a.astype(np.int64, copy=False)


def outcome_counts(codes):
    """Reduce the target axis (axis 0), preserving all named budget axes."""
    codes = _codes(codes)
    if codes.ndim < 1:
        raise ValueError('Missing target axis.')
    return np.stack([(codes == i).sum(axis=0) for i in range(len(OUTCOMES))], axis=-1)


def anchor_transitions(actual, mean_gap, median_gap):
    """Count a 4-by-4-by-4 cube for one cell, not independent marginal rates.

    Apply the desired cohort or common-valid mask consistently before calling.
    Each axis is in OUTCOMES order; e.g., transitions[1,1,1] is persistent
    mean-only success and transitions[1,:,:].sum() is its actual-only base.
    """
    a, m, h = map(_codes, (actual, mean_gap, median_gap))
    if a.ndim != 1 or a.shape != m.shape or a.shape != h.shape:
        raise ValueError('Transitions need three matched target vectors for one cell.')
    q = len(OUTCOMES)
    return np.bincount(a*q*q + m*q + h, minlength=q**3).reshape(q, q, q)


def minimum_breadth(passed):
    """First passing k or +infinity, for every target at one cap and budget.

    Columns must be the complete k=0,...,d grid in order. Check monotonicity
    rather than silently smoothing a solver or pairing error.
    """
    a = np.asarray(passed)
    if a.ndim != 2 or a.shape[1] < 1 or a.dtype.kind != 'b':
        raise ValueError('Expected a Boolean target-by-breadth matrix.')
    if np.any(a[:, :-1] & ~a[:, 1:]):
        raise ValueError('Increasing k removes a success; check ordering and inputs.')
    return np.where(a.any(axis=1), a.argmax(axis=1), np.inf)


def finite_cost_pairs(mean_cost, median_cost):
    """Return common finite cost pairs (two columns; original unit scale)."""
    m, h = (np.asarray(x, dtype=float) for x in (mean_cost, median_cost))
    if m.shape != h.shape or m.ndim != 1:
        raise ValueError('Costs must have paired target rows for one (k,c) cell.')
    if np.any(np.isnan(m) | np.isnan(h) | (m < 0) | (h < 0)):
        raise ValueError('Costs must be nonnegative finite numbers or +infinity.')
    valid = np.isfinite(m) & np.isfinite(h)
    return np.column_stack((m[valid], h[valid]))


def paired_spend_pp(mean_cost, median_cost):
    """Signed median-minus-mean total percentage points on all finite pairs.

    Input costs are total gain on unit-scale task scores; output is *not*
    conditioned on a finite B. Caller reports returned length and total N.
    """
    m, h = finite_cost_pairs(mean_cost, median_cost).T
    return 100 * (h - m)


def effort_quantiles_pp(mean_cost, median_cost):
    """Finite-pair N and three (Q1, median, Q3) rows: mean cost, median cost, Δ.

    No finite B filter. The median of the signed differences is generally not
    the difference of the medians. Quantiles use linear rank interpolation.
    """
    m, h = finite_cost_pairs(mean_cost, median_cost).T
    return len(m), (
        np.quantile(100 * np.stack((m, h, h-m)), [.25, .5, .75], axis=1, method='linear').T
        if len(m) else None
    )


def illustration_index(stable_id, reference_rank, codes):
    """Find the outline's locked, deterministic example; None on an empty cohort."""
    ids, rank, codes = np.asarray(stable_id), np.asarray(reference_rank), _codes(codes)
    if ids.ndim != 1 or ids.shape != rank.shape or rank.shape != codes.shape:
        raise ValueError('Example selection requires aligned target IDs, ranks, and outcomes.')
    if len(ids) == 0:
        return None
    if (ids.dtype.kind != 'U' or len(np.unique(ids)) != len(ids)
            or any(not v.strip() for v in ids)
            or rank.dtype.kind not in 'iu' or np.any(rank < 1)):
        raise ValueError('Require distinct archive IDs and positive verified mean ranks.')
    # Mean-only and median-only have the same priority, not separate ranking pools.
    priorities = np.take([0, 1, 1, 2], codes)
    return int(np.lexsort((ids, rank, priorities))[0])


def first_tested_cap_counts(reachable, n):
    """First-reaching cap-bin counts plus never reaching on the tested grid.

    Counts in adjacent cells use the same targets and nested absolute caps, so
    a higher count adds new targets without losing any previously reachable.
    Bins are only brackets between successive tested caps.
    """
    c = np.asarray(reachable)
    if (c.ndim != 1 or not len(c) or c.dtype.kind not in 'iu' or np.any(c < 0)
            or np.any(c > n) or np.any(c[1:] < c[:-1])):
        raise ValueError('Require monotone counts on one fixed cap-grid cohort.')
    return np.diff(np.r_[0, c.astype(np.int64), n])


def marked_breadths(d):
    """Return exact integer ceilings for 10%, 25%, 50%, and 100% of tasks."""
    if not isinstance(d, (int, np.integer)) or d <= 0:
        raise ValueError('d must be a positive task count.')
    return tuple(dict.fromkeys((d+q-1)//q for q in (10, 4, 2, 1)))
