"""Cohort display of both directions of exact mean–median ordering."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, PercentFormatter

from orderings import Directions, mode_counts
from vector import tex_font_size


@dataclass(frozen=True)
class ComparisonDomains:
    """Same entrant IDs and cap convention in two nested additive domains."""

    board: str
    entrant_ids: Sequence[str]
    narrow: Sequence[Directions]
    full: Sequence[Directions]
    full_cap_points: int = 100

    def summaries(self) -> tuple[dict[str, int], dict[str, int]]:
        if self.full_cap_points < 20:
            raise ValueError("full cap range must include 0 to 20 points")
        bounds = (mode_counts(self.entrant_ids, self.narrow),
                  mode_counts(self.entrant_ids, self.full))
        flags = ("mean_fewer", "median_fewer", "mean_only_reachable", "median_only_reachable")
        full_by_entrant = {d.entrant: d for d in self.full}
        for d in self.narrow:
            wide = full_by_entrant[d.entrant]
            if d.resolved and wide.resolved and any(getattr(d, key) and not getattr(wide, key)
                                                    for key in flags):
                raise ValueError(f"{self.board!r}/{d.entrant!r}: direction lost in wider cap domain")
        return bounds


FINITE_FILL = "#36577D"
NEEDS_EDGE = "#793A20"
UNKNOWN_EDGE = "#555555"


def reversal_handles(unresolved: bool = False) -> list[Patch]:
    handles = [Patch(facecolor=FINITE_FILL, edgecolor=FINITE_FILL, linewidth=0.65,
                     label="Finite at both witnesses"),
               Patch(facecolor="white", edgecolor=NEEDS_EDGE, linewidth=0.65, hatch="////",
                     label="Needs one unreachable rule")]
    if unresolved:
        handles.append(Patch(facecolor="white", edgecolor=UNKNOWN_EDGE, linewidth=0.65, hatch="....",
                             label="Unresolved"))
    return handles


def plot_reversal_counts(ax, domains: ComparisonDomains, *, min_font_bp: float) -> bool:
    """Two same-cohort bars; place alongside another board and/or mechanisms.

    Bar length sums disjoint reversal modes, not direction counts across
    different targets. The unresolved suffix, if any, is only an upper bound.
    Nonnominal estimates, jitter, and confidence intervals do not apply.
    """
    n = len(domains.entrant_ids)
    unresolved = False
    for y, counts in zip((1, 0), domains.summaries(), strict=True):
        f = counts["reversal_finite"]
        u = counts["reversal_needs_unreachability"]
        waiting = counts["unresolved"]
        styles = ((f, 0, FINITE_FILL, None), (u, f, NEEDS_EDGE, "////"),
                  (waiting, f + u, UNKNOWN_EDGE, "...."))
        for c, offset, color, hatch in styles:
            if c:
                ax.barh(y, c / n, height=0.3, left=offset / n, linewidth=0.65,
                        edgecolor=color, facecolor=color if hatch is None else "white", hatch=hatch)
        # Always show exact counts, including zero-size segments.
        text = f"{f + u}/{n} reversals ({f} finite, {u} one-sided)"
        if waiting:
            text += f"; {waiting} unresolved"
            unresolved = True
        ax.text(0.01, y + 0.26, text, fontsize=tex_font_size(min_font_bp), va="bottom")
    ax.set_title(domains.board, loc="left", fontweight="bold",
                 fontsize=tex_font_size(min_font_bp + 1))
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.35, 1.62)
    ax.set_yticks((1, 0), labels=("0--20", f"0--{domains.full_cap_points}"))
    ax.tick_params(axis="y", length=0)
    ax.xaxis.set_major_locator(FixedLocator([0, 0.25, 0.5, 0.75, 1]))
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x", color="#D2D2D2", linewidth=0.55)
    return unresolved
