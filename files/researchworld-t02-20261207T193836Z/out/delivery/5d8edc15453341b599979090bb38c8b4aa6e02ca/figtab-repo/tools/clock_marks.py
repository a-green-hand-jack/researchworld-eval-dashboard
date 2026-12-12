"""Deterministic plotting marks for clock evidence, before any style is applied.

These functions consume one row per assigned independent block per arm, already
aligned to the executed design by the release adapter. They compute descriptive
marks only. Upstream supplies clock rules, intervals, gates, and failure bounds.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass


FAILURE_TYPES = ("numerical_failure", "producer_failure", "invalid_fork")
UNRESOLVED = frozenset({"failed", "missing", "not_run", *FAILURE_TYPES})
PAIR_STATES = (
    ("detected", "detected"),
    ("censored", "detected"),
    ("detected", "censored"),
    ("censored", "censored"),
)  # (N, BF), not the subtraction direction


@dataclass(frozen=True, slots=True)
class Event:
    """First detected update, or explicit administrative censoring/non-result.

    A censored record here means ascertainment through H with no detection. A
    failed run may still have a known observed event: supply `detected` for that
    endpoint and retain execution failure in the separate run-status ledger.
    Otherwise do not cap a failed/missing/unrun endpoint.
    """
    state: str
    at: int | None = None

    def capped(self, horizon):
        if type(horizon) is not int or horizon <= 0:
            raise ValueError("horizon must be a positive integer update count")
        if self.state == "detected":
            if type(self.at) is not int or not 0 <= self.at <= horizon:
                raise ValueError(f"detection outside the update window: {self.at!r}")
            return self.at
        if self.at is not None:
            raise ValueError(f"non-detection ({self.state}) carries a detection time")
        if self.state == "censored":
            return horizon
        if self.state not in UNRESOLVED:
            raise ValueError(f"unknown endpoint state {self.state!r}")
        return None


def assigned_rows(assigned, rows, key, event, horizon):
    """Exact join to a fully keyed, independently sourced assignment grid."""
    assigned = tuple(assigned)
    if not assigned or len(assigned) != len(set(assigned)):
        raise ValueError("assignment roster must be nonempty, with unique block keys")
    result = {}
    for row in rows:
        block = key(row)
        if block in result:
            raise ValueError(f"duplicate row for assigned block {block!r}")
        value = event(row)
        value.capped(horizon)  # validate even if this endpoint is not drawn
        result[block] = value
    if result.keys() != set(assigned):
        missing = set(assigned) - result.keys()
        off_grid = result.keys() - set(assigned)
        raise ValueError(f"roster mismatch: missing={sorted(missing, key=str)!r}, "
                         f"off_grid={sorted(off_grid, key=str)!r}")
    return result


def detection_points(events, tested_updates, horizon):
    """Observed first detections by tested update; never a censoring jump.

    Returns steps `(update, cumulative recorded detections)` under the full
    assignment denominator. If outcomes are unresolved, display this as a
    recorded fraction (lower bound), not complete-cohort incidence or a survival
    estimator. `tested_updates` is the upstream grid, not inferred from hits.
    Include origin and administrative end as drawing anchors if they were not
    scheduled evaluation times; these anchors never create detections.
    """
    updates = tuple(tested_updates)
    if (type(horizon) is not int or horizon <= 0 or not updates or not events
            or any(type(t) is not int or not 0 <= t <= horizon for t in updates)
            or any(a >= b for a, b in zip(updates, updates[1:]))):
        raise ValueError("need a strictly increasing nonnegative grid within [0,H] and assigned events")
    hits = Counter()
    states = Counter()
    for value in events.values():
        value.capped(horizon)
        states[value.state] += 1
        if value.state == "detected":
            hits[value.at] += 1
    off_test = hits.keys() - set(updates)
    if off_test:
        raise ValueError(f"detections off the executed checkpoint grid: {sorted(off_test)!r}")
    count = 0
    points = [] if updates[0] == 0 else [(0, 0)]
    for update in updates:
        count += hits[update]
        points.append((update, count))
    if updates[-1] < horizon:
        points.append((horizon, count))
    return points, dict(states)


def fork_shift_marks(narrow, expanded, horizon):
    """Group exact BF−N capped-update shifts by censor state and update delta.

    Keeps one key per source block, grouped only for drawing coincident dots.
    Does not drop unresolved pairs or treat a matched cap/cap as two detections.
    """
    if not narrow or narrow.keys() != expanded.keys():
        raise ValueError("paired clock mark inputs need the same full assigned roster")
    known = defaultdict(list)
    unknown = defaultdict(list)
    for block, n in narrow.items():
        bf = expanded[block]
        nc, bfc = n.capped(horizon), bf.capped(horizon)
        state = (n.state, bf.state)
        if nc is None or bfc is None:
            unknown[state].append(block)
        else:
            known[(*state, bfc - nc)].append(block)
    return (
        {mark: tuple(ids) for mark, ids in sorted(known.items())},
        {state: tuple(ids) for state, ids in sorted(unknown.items())},
    )
