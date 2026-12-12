"""Paper-facing semantics for strict crossing brackets (not an analysis solver)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    CERTIFIED = "certified impossible"
    WITNESSED = "witnessed possible"
    UNRESOLVED = "unresolved"
    UNDEFINED = "no strict baseline decision"


def _integer(value: int, minimum: int, field: str) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer ≥ {minimum}: {value!r}")


@dataclass(frozen=True)
class Bracket:
    """Integer bounds for K, the minimum edit count for a strict crossing.

    When ``unreachable`` is true, both endpoints are null (the true K is
    infinite). Otherwise ``lower=None`` means no strict baseline decision and
    ``upper=None`` alone means no finite witness. Any numerical tolerances are
    applied by the analysis, not here.
    """

    lower: int | None
    upper: int | None = None
    unreachable: bool = False

    def __post_init__(self) -> None:
        if type(self.unreachable) is not bool:
            raise ValueError("unreachable must be an explicit Boolean")
        if self.unreachable:
            if self.lower is not None or self.upper is not None:
                raise ValueError("proved unreachability is distinct from a numeric bracket")
        elif self.lower is None:
            if self.upper is not None:
                raise ValueError("a missing baseline decision has no bracket")
        else:
            _integer(self.lower, 1, "lower endpoint")
            if self.upper is not None:
                _integer(self.upper, self.lower, "upper endpoint")

    @property
    def defined(self) -> bool:
        return self.unreachable or self.lower is not None

    def validate_capacity(self, eligible: int) -> None:
        _integer(eligible, 0, "eligible row count")
        if self.upper is not None and self.upper > eligible:
            raise ValueError(f"witness budget {self.upper} exceeds capacity {eligible}")

    def state(self, budget: int, *, eligible: int | None = None) -> State:
        """At-most-k feasibility, not exactly-k random reversal probability."""
        _integer(budget, 0, "budget")
        if eligible is not None:
            self.validate_capacity(eligible)
            budget = min(budget, eligible)
        if not self.defined:
            return State.UNDEFINED
        if self.unreachable or budget < self.lower:
            return State.CERTIFIED
        if self.upper is not None and self.upper <= budget:
            return State.WITNESSED
        return State.UNRESOLVED

    def label(self) -> str:
        if self.unreachable:
            return "unreachable"
        if not self.defined:
            return "n/a"
        if self.upper is None:
            return f"≥{self.lower} (open)"
        if self.lower == self.upper:
            return str(self.lower)
        return f"[{self.lower}, {self.upper}]"


def state_counts(
    cases: Iterable[Bracket], budget: int, *, eligible: int | None = None
) -> dict[State, int]:
    """Keep undefined decisions in the case denominator, never as stability."""
    counts = dict.fromkeys(State, 0)
    for case in cases:
        counts[case.state(budget, eligible=eligible)] += 1
    return counts


def leader_bracket(
    roster: Iterable[str], leader: str | None, by_challenger: Mapping[str, Bracket]
) -> Bracket:
    """Reduce complete original-leader-vs-all results, never runner-up only.

    Pass ``leader=None`` for a tied or otherwise unresolved original leader.
    If all but some unreachable challengers have open upper ends, the winner
    endpoint stays open; if all are proved unreachable so is the endpoint.
    """
    roster = tuple(roster)
    names = set(roster)
    if len(names) != len(roster) or len(names) < 2:
        raise ValueError("leader reduction needs a distinct roster of at least two entrants")
    if leader is None:
        if by_challenger:
            raise ValueError("cannot assign leader contrasts to a non-unique decision")
        return Bracket(None)
    if leader not in names or set(by_challenger) != names - {leader}:
        raise ValueError("leader contrasts must cover every original challenger exactly once")
    if any(not b.defined for b in by_challenger.values()):
        raise ValueError("resolve the leader's baseline status before aggregating contrasts")
    reachable_or_open = [b for b in by_challenger.values() if not b.unreachable]
    if not reachable_or_open:
        return Bracket(None, unreachable=True)
    lower = min(b.lower for b in reachable_or_open)
    upper = min((b.upper for b in reachable_or_open if b.upper is not None), default=None)
    return Bracket(lower, upper)


@dataclass(frozen=True)
class Difference:
    """Bounds on left minus right; None denotes an unbounded numeric endpoint."""

    lower: int | None = None
    upper: int | None = None
    note: str | None = None
    sign: int = 0  # 0 = no strict sign identified, not a finding of equality

    def label(self) -> str:
        if self.note is not None:
            return self.note
        if self.lower == self.upper and self.lower is not None:
            return str(self.lower)
        lo = "−∞" if self.lower is None else str(self.lower)
        hi = "+∞" if self.upper is None else str(self.upper)
        return f"{'(' if self.lower is None else '['}{lo}, {hi}{')' if self.upper is None else ']'}"


def difference(left: Bracket, right: Bracket) -> Difference:
    """Do not use infinity arithmetic for jointly unreachable cases.

    Before calling, retain both original order directions: this only compares
    budgets for those respective directions. It is not a statistical interval.
    """
    if not left.defined or not right.defined:
        return Difference(note="n/a (no strict baseline)")
    if left.unreachable and right.unreachable:
        return Difference(note="both unreachable")
    if left.unreachable or right.unreachable:
        other = right if left.unreachable else left
        side = "left" if left.unreachable else "right"
        if other.upper is None:
            return Difference(note=f"{side} unreachable; other open")
        return Difference(note=f"{side} unreachable; other finite", sign=1 if left.unreachable else -1)
    lo = None if right.upper is None else left.lower - right.upper
    hi = None if left.upper is None else left.upper - right.lower
    sign = 1 if lo is not None and lo > 0 else -1 if hi is not None and hi < 0 else 0
    return Difference(lo, hi, sign=sign)


@dataclass(frozen=True)
class PairedEnvelope:
    """Bounds on the left-minus-right fraction with at-most-k crossings.

    Store integer numerators and denominator for exact rounding downstream.
    Undefined cases count separately; a zero defined denominator has no
    fraction. These are partial-identification bounds, not sampling intervals.
    """

    lower_count: int
    upper_count: int
    defined: int
    undefined: int


def paired_envelope(
    cases: Iterable[tuple[Bracket, Bracket]],
    budget: int,
    *,
    left_eligible: int | None = None,
    right_eligible: int | None = None,
) -> PairedEnvelope:
    """Aggregate paired case bounds within a stated direction stratum."""
    _integer(budget, 0, "budget")
    lower = upper = defined = undefined = 0
    for left, right in cases:
        a = left.state(budget, eligible=left_eligible)
        b = right.state(budget, eligible=right_eligible)
        if State.UNDEFINED in (a, b):
            undefined += 1
            continue
        defined += 1
        lower += int(a is State.WITNESSED) - int(b is not State.CERTIFIED)
        upper += int(a is not State.CERTIFIED) - int(b is State.WITNESSED)
    return PairedEnvelope(lower, upper, defined, undefined)


def random_budget_feasible(budget: int, eligible: int) -> bool:
    """Exactly k distinct originally eligible rows must exist, even for k=0."""
    _integer(budget, 0, "budget")
    _integer(eligible, 0, "eligible row count")
    return budget <= eligible
