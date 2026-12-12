"""Count matched observed-to-diagnostic frontier transitions.

Inputs are the analysis's adjudicated case classes, not inferred from printed
marginal rates. The caller supplies the exact stable case set, and the set who
clear the analysis's applicability check, e.g. both thresholds attainable
before and after equalizing aggregate improvements.
"""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Set

from paired_display import CATEGORIES

ORDER = tuple(key for key, _ in CATEGORIES)
HEADS = ("Mean", "Median", "Reversal", "Equal", "Empty", "Unresolved")
ROW_NAMES = ("Mean adv. only", "Median adv. only", "Reversal", "Equal, nonempty", "Both empty", "Unresolved")


@dataclass(frozen=True)
class TransitionCounts:
    n_full: int
    n_retained: int
    full: dict[tuple[str, str], int]
    retained: dict[tuple[str, str], int]


def paired_transition_counts(
    before: Mapping[str, str],
    after: Mapping[str, str],
    retained_cases: Set[str],
) -> TransitionCounts:
    if set(before) != set(after):
        raise ValueError("transition display requires exactly the same case keys before and after")
    if not retained_cases <= before.keys():
        raise ValueError("retained cases must be a subset of the paired transition cases")
    unknown_labels = (set(before.values()) | set(after.values())) - set(ORDER)
    if unknown_labels:
        raise ValueError(f"invalid frontier categories: {unknown_labels!r}")
    full = Counter((kind, after[case]) for case, kind in before.items())
    retained = Counter((before[case], after[case]) for case in retained_cases)
    keys = [(a, b) for a in ORDER for b in ORDER]
    return TransitionCounts(len(before), len(retained_cases),
                            {key: full[key] for key in keys}, {key: retained[key] for key in keys})


def write_transition_table(panels: Mapping[str, TransitionCounts], out: Path, *, retained_label: str = "retained") -> None:
    """Render a supporting fragment. Labels are controlled TeX strings.

    Each cell gives full / retained cases. The caption must identify how
    the retained set was chosen and give the before and after conditions.
    """
    if not panels:
        raise ValueError("need at least one panel")
    row_end = r" \\"
    rows = [r"% Requires booktabs. Center at natural size.",
            r"\begingroup\small\setlength{\tabcolsep}{3pt}",
            r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
            r"Before $\backslash$ After & " + " & ".join(HEADS) + row_end]
    keys = {(a, b) for a in ORDER for b in ORDER}
    for panel, counts in panels.items():
        if set(counts.full) != keys or set(counts.retained) != keys or not all(
            0 <= counts.retained[k] <= counts.full[k] for k in keys
        ):
            raise ValueError(f"invalid transition table for {panel}")
        if sum(counts.full.values()) != counts.n_full or sum(counts.retained.values()) != counts.n_retained:
            raise ValueError(f"transition counts do not sum to stated denominators for {panel}")
        rows.extend([r"\midrule", rf"\multicolumn{{7}}{{@{{}}l}}{{\textbf{{{panel}}}: "
                     rf"{counts.n_full:,} full, {counts.n_retained:,} {retained_label}}}" + row_end])
        for key, name in zip(ORDER, ROW_NAMES, strict=True):
            cells = [f"{counts.full[key, nxt]:,}/{counts.retained[key, nxt]:,}" for nxt in ORDER]
            rows.append(" & ".join([name, *cells]) + row_end)
    rows.extend([r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(rows), encoding="utf-8")
