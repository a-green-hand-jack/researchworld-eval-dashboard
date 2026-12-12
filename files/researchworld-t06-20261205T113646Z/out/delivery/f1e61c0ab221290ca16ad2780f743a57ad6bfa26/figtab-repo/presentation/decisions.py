"""Exact display arithmetic, applied only to analysis-verified endpoints.

A rendered bracket is an identification bracket for one finite family, not a
confidence interval. Never infer an endpoint from a tolerance, heuristic hit,
or failed search here. File adapters must verify analysis status explicitly.
"""

from dataclasses import dataclass
from enum import Enum, IntEnum
from fractions import Fraction
from typing import Mapping


class Sign(IntEnum):
    NEGATIVE = -1
    TIE = 0
    POSITIVE = 1
    INDETERMINATE = 2

    @property
    def strict(self) -> bool:
        return self in (Sign.POSITIVE, Sign.NEGATIVE)


class Decision(Enum):
    STABLE = 'verified stable'
    LOSS = 'witnessed loss of order'
    UNRESOLVED = 'unresolved'


@dataclass(frozen=True)
class Endpoints:
    """Largest certified stable budget and smallest checked loss budget known.

    Assumes a verified strict baseline. Zero is the minimum stable endpoint;
    no witness means ``loss_by=None``. A loss at equality counts as a witness.
    """

    stable_through: int
    loss_by: int | None

    def __post_init__(self) -> None:
        if type(self.stable_through) is not int or self.stable_through < 0:
            raise ValueError('stable_through must be a nonnegative integer')
        if self.loss_by is not None and (
            type(self.loss_by) is not int or self.loss_by <= self.stable_through
        ):
            raise ValueError('loss_by must be strictly above stable_through')

    def at(self, k: int) -> Decision:
        if type(k) is not int or k < 0:
            raise ValueError('k must be a nonnegative integer')
        if k <= self.stable_through:
            return Decision.STABLE
        if self.loss_by is not None and k >= self.loss_by:
            return Decision.LOSS
        return Decision.UNRESOLVED


@dataclass(frozen=True)
class Counts:
    stable: int
    witnessed: int
    unresolved: int

    def __post_init__(self) -> None:
        for n in (self.stable, self.witnessed, self.unresolved):
            if type(n) is not int or n < 0:
                raise ValueError('decision counts must be nonnegative integers')

    @property
    def total(self) -> int:
        return self.stable + self.witnessed + self.unresolved

    def bracket(self) -> tuple[Fraction, Fraction]:
        if self.total == 0:
            raise ValueError('empty contrast family has no susceptibility fraction')
        return Fraction(self.witnessed, self.total), Fraction(self.total - self.stable, self.total)


def counts_at(cases: Mapping[str, Endpoints], k: int) -> Counts:
    """Summarize a fixed family of unique strict baseline contrasts at budget k."""
    if type(k) is not int or k < 0:
        raise ValueError('k must be a nonnegative integer')
    decisions = [case.at(k) for case in cases.values()]
    return Counts(decisions.count(Decision.STABLE), decisions.count(Decision.LOSS),
                  decisions.count(Decision.UNRESOLVED))


@dataclass(frozen=True)
class PairedFamilies:
    """Common IDs—not necessarily common directions—across verdict streams."""

    all_ids: tuple[str, ...]
    concordant: tuple[str, ...]
    opposite: tuple[str, ...]
    not_both_strict: tuple[str, ...]

    @property
    def own_order(self) -> tuple[str, ...]:
        return tuple(sorted(self.concordant + self.opposite))


def paired_families(human: Mapping[str, Sign], gpt: Mapping[str, Sign]) -> PairedFamilies:
    """Both inputs must use the same canonical orientation and complete ID set."""
    if human.keys() != gpt.keys():
        raise ValueError('paired streams differ in the set of contrast IDs')
    all_ids = tuple(sorted(human))
    concordant, opposite, excluded = [], [], []
    for pair in all_ids:
        h, g = human[pair], gpt[pair]
        if not isinstance(h, Sign) or not isinstance(g, Sign):
            raise ValueError(f'{pair!r} lacks a mapped baseline sign status')
        if not (h.strict and g.strict):
            excluded.append(pair)
        elif h == g:
            concordant.append(pair)
        else:
            opposite.append(pair)
    return PairedFamilies(all_ids, tuple(concordant), tuple(opposite), tuple(excluded))


def difference_bracket(human: Counts, gpt: Counts) -> tuple[Fraction, Fraction]:
    """Conservative human-minus-GPT-4 bracket; caller must use identical IDs."""
    if human.total != gpt.total:
        raise ValueError('paired brackets must be over the same family')
    h_lo, h_hi = human.bracket()
    g_lo, g_hi = gpt.bracket()
    return h_lo - g_hi, h_hi - g_lo


def decision_text(counts: Counts) -> str:
    """Loss and not-ruled-out fractions, retaining the study denominators."""
    if counts.total == 0:
        return 'not defined (0 contrasts)'
    return f'[{counts.witnessed}/{counts.total}, {counts.total - counts.stable}/{counts.total}]'
