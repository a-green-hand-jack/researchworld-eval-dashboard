"""Summarize exact comparison evidence supplied by the inverse-frontier analysis.

Do not derive these flags from the sampled additive grid. Each means a strict
ordering is witnessed at a cap in the stated domain; 'joint' additionally
requires both rules to reach sole first at that same cap.
"""

from collections import Counter
from dataclasses import dataclass, fields

DOMAINS = (20, 100)  # upper inclusive cap, in points on [0,100]
CATEGORIES = ("mean_only", "median_only", "reversal_joint", "reversal_needs_infeasibility", "no_difference")


@dataclass(frozen=True)
class Reversal:
    board: str
    entrant: str
    max_cap: int
    mean_less: bool
    median_less: bool
    mean_less_joint: bool
    median_less_joint: bool

    def check(self):
        for name in ("mean_less", "median_less", "mean_less_joint", "median_less_joint"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"non-Boolean or unresolved exact comparison: {self}")
        if type(self.max_cap) is not int or self.max_cap not in DOMAINS:
            raise ValueError(f"undefined cap domain: {self}")
        if (self.mean_less_joint and not self.mean_less) or (self.median_less_joint and not self.median_less):
            raise ValueError(f"jointly feasible ordering is not included in overall ordering: {self}")

    @property
    def category(self):
        if self.mean_less and self.median_less:
            return ("reversal_joint" if self.mean_less_joint and self.median_less_joint
                    else "reversal_needs_infeasibility")
        if self.mean_less:
            return "mean_only"
        if self.median_less:
            return "median_only"
        return "no_difference"


def summarize(boards, records):
    """Exactly one observation per matched entrant and domain; return disjoint counts."""
    boards = tuple(boards)
    ids = {(b.key, entrant) for b in boards for entrant in b.matched}
    table = {}
    for r in records:
        r.check()
        key = r.board, r.entrant, r.max_cap
        if key[:2] not in ids or key in table:
            raise ValueError(f"duplicate or out-of-cohort reversal summary: {r}")
        table[key] = r
    for cohort_id in ids:
        a, b = [table.get((*cohort_id, depth)) for depth in DOMAINS]
        if a is None or b is None:
            raise ValueError(f"incomplete exact cap-domain summary for {cohort_id}")
        if any(getattr(a, field.name) and not getattr(b, field.name) for field in fields(a)[3:]):
            raise ValueError(f"cap-domain nesting violated by {cohort_id}")
    results = []
    for b in boards:
        for depth in DOMAINS:
            counts = Counter(table[b.key, entrant, depth].category for entrant in b.matched)
            results.append(dict(board=b.key, max_cap=depth, denominator=len(b.matched),
                                **{k: counts[k] for k in CATEGORIES}))
    return results
