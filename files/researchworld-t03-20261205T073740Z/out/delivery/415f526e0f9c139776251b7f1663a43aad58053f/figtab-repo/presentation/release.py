"""C3: release risk and realized coverage for the locked evaluation policies."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor, isclose
from pathlib import Path
from typing import Sequence

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .style import BLUE, GRID, INK, MUTED, ORANGE, Estimate, horizontal_measure, rc, write_pdf


@dataclass(frozen=True)
class PolicyPoint:
    label: str
    attempts: int
    released: int
    wrong: int
    coverage: Estimate
    risk: Estimate

    def __post_init__(self) -> None:
        if not self.label or not self.attempts > 0 or not 0 <= self.wrong <= self.released <= self.attempts:
            raise ValueError(f"invalid evaluation counts for {self.label!r}")
        self.coverage.validate_range(0, 1, "coverage")
        self.risk.validate_range(0, 1, "wrong-release risk")
        if self.coverage.value is None or not isclose(self.coverage.value, self.released / self.attempts,
                                                     abs_tol=1e-8):
            raise ValueError(f"coverage must be releases / all attempts: {self.label}")
        if self.released:
            if self.risk.value is None or not isclose(self.risk.value, self.wrong / self.released,
                                                     abs_tol=1e-8):
                raise ValueError(f"risk must be wrong releases / releases: {self.label}")
        elif self.risk.value is not None:
            raise ValueError(f"no-release risk must be undefined: {self.label}")


@dataclass(frozen=True)
class Decision:
    policy: str
    risk_target: float
    coverage_target: float
    risk_upper_95: float | None
    coverage_lower_95: float
    risk_lower_975: float | None
    coverage_upper_975: float
    verdict: str

    def check(self, point: PolicyPoint) -> None:
        if self.policy != point.label or not (0 < self.risk_target < 1 and 0 < self.coverage_target < 1):
            raise ValueError("decision targets and point must denote the primary policy")
        if not 0 <= self.coverage_lower_95 <= point.coverage.value <= self.coverage_upper_975 <= 1:
            raise ValueError("coverage bounds must contain the observed primary coverage")
        released = bool(point.released)
        if released:
            if (self.risk_lower_975 is None or self.risk_upper_95 is None or
                    not 0 <= self.risk_lower_975 <= point.risk.value <= self.risk_upper_95 <= 1):
                raise ValueError("risk bounds must contain the observed primary risk")
        elif self.risk_lower_975 is not None or self.risk_upper_95 is not None:
            raise ValueError("no-release risk limits must be undefined")
        passes = (released and self.risk_upper_95 < self.risk_target and
                  self.coverage_lower_95 >= self.coverage_target)
        fails = ((released and self.risk_lower_975 > self.risk_target) or
                 self.coverage_upper_975 < self.coverage_target)
        expected = "pass" if passes else "out of spec" if fails else "inconclusive"
        if self.verdict != expected:
            raise ValueError(f"logged verdict {self.verdict!r} does not match locked rule ({expected!r})")


@dataclass(frozen=True)
class PairedContrast:
    comparator: str
    correct: Estimate
    wrong: Estimate
    coverage: Estimate

    def check(self, primary: PolicyPoint, comparator: PolicyPoint) -> None:
        if self.comparator != comparator.label or primary.attempts != comparator.attempts:
            raise ValueError("contrast must use the matched evaluation attempts")
        n = primary.attempts
        wrong_difference = primary.wrong - comparator.wrong
        release_difference = primary.released - comparator.released
        for label, measure, implied in (
            ("correct", self.correct, release_difference - wrong_difference),
            ("wrong", self.wrong, wrong_difference),
            ("coverage", self.coverage, release_difference),
        ):
            measure.validate_range(-1, 1, label)
            if measure.value is None or not isclose(measure.value, implied / n, abs_tol=1e-8):
                raise ValueError(f"{label} contrast must be primary minus comparator per attempt")


def _limit(value: float | None, target: float) -> str:
    if value is None:
        return "undefined"
    # Keep a near-threshold decision legible without routinely using spurious precision.
    for decimals in range(2, 6):
        text = f"{value:.{decimals}%}"
        if value == target or text != f"{target:.{decimals}%}":
            return text
    return f"{'<' if value < target else '>'}{target:.2%}"


def render_release(points: Sequence[PolicyPoint], decision: Decision, contrast: PairedContrast,
                   output: Path, *, width_in: float = 5.5) -> None:
    """Render measured operating points and one episode-paired contrast.

    Decisions and all intervals are supplied, not estimated by this renderer.
    Release risk is not plotted for zero-release policies (still in the ledger).
    """
    if not points or len({point.label for point in points}) != len(points):
        raise ValueError("release points must have unique labels")
    if len({point.attempts for point in points}) != 1:
        raise ValueError("plot designed for policies on the same evaluation episodes")
    by_label = {p.label: p for p in points}
    if (decision.policy not in by_label or contrast.comparator not in by_label or
            decision.policy == contrast.comparator):
        raise ValueError("provide both the primary and a distinct comparison point")
    primary, comparator = by_label[decision.policy], by_label[contrast.comparator]
    decision.check(primary)
    contrast.check(primary, comparator)
    cov_target = decision.coverage_target * 100
    risk_target = decision.risk_target * 100
    coverage = [100 * x for point in points for x in point.coverage.values()]
    risks = [100 * x for point in points for x in point.risk.values()]
    xmin = max(0, 5 * floor(min(*coverage, cov_target, decision.coverage_lower_95 * 100) / 5) - 5)
    xmax = min(100, 5 * ceil(max(*coverage, cov_target, decision.coverage_upper_975 * 100) / 5) + 5)
    ymax = min(100, 5 * ceil((max(risks + [risk_target, 100 * (decision.risk_upper_95 or 0)]) + 1) / 5))
    ordered = [primary, *(p for p in points if p is not primary)]
    others = ("s", "^", "D", "v", "P", "X", "h", "p")
    if len(ordered) > 1 + len(others):
        raise ValueError("need a display split to accommodate additional release policies")

    with rc():
        height = max(4.32, 4.32 + 0.21 * (len(ordered) - 6))
        fig = Figure(figsize=(width_in, height))
        lower_panel = 1.85 / height
        upper_top = 1.0 - 0.38 / height
        duty = fig.add_axes([0.124, lower_panel, 0.466, upper_top - lower_panel])
        duty.spines[["top", "right"]].set_visible(False)
        duty.set_axisbelow(True)
        duty.grid(color=GRID, lw=0.55)
        duty.axvline(cov_target, color=MUTED, ls=(0, (4, 3)), lw=0.8, zorder=2)
        duty.axhline(risk_target, color=MUTED, ls=(0, (4, 3)), lw=0.8, zorder=2)
        locator = MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10])
        x_ticks = [v for v in locator.tick_values(xmin, xmax)
                   if xmin <= v <= xmax and abs(v - cov_target) > 0.08 * (xmax - xmin)]
        duty.set_xticks(sorted((*x_ticks, cov_target)))
        duty.yaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
        duty.set_xlim(xmin - 0.025 * (xmax - xmin), xmax + 0.025 * (xmax - xmin))
        duty.set_ylim(-0.04 * ymax, 1.04 * ymax)
        duty.set_xlabel("Coverage (% of attempts)", labelpad=2.5)
        duty.set_ylabel("Wrong releases (% of releases)", labelpad=3.0)
        fig.text(0.124, 1 - 0.22 / height, "a   Locked policies", fontweight="bold", va="center")

        ledger = fig.add_axes([0.627, lower_panel, 0.365, upper_top - lower_panel], frameon=False)
        ledger.set(xlim=(0, 1), ylim=(0, 1), xticks=[], yticks=[])
        ledger_height_in = height * (upper_top - lower_panel)
        ledger_header_y = 1 - 0.085 / ledger_height_in
        ledger.text(0.66, ledger_header_y, "Shown", ha="center", va="center")
        ledger.text(0.90, ledger_header_y, "Wrong", ha="center", va="center")
        ledger.hlines(1 - 0.19 / ledger_height_in, 0, 1, color=GRID, lw=0.65)
        for i, point in enumerate(ordered):
            emphasis = point is primary
            marker = "o" if emphasis else others[i - 1]
            color = BLUE if emphasis else ORANGE if point is comparator else MUTED
            y_text = 1 - (0.32 + i * 0.21) / ledger_height_in
            nearby = (point.label == "Gap only" and point.risk.value is not None and primary.risk.value is not None
                      and abs(point.coverage.value - primary.coverage.value) < 0.01
                      and abs(point.risk.value - primary.risk.value) < 0.002)
            # A larger open symbol can remain visible around the ring at a
            # nearly coincident control, without perturbing either coordinate.
            kwargs = dict(marker=marker, color=color, markerfacecolor="none" if nearby else "white", linestyle="none",
                          markersize=6.1 if emphasis else 8.8 if nearby else 4.9,
                          markeredgewidth=1.4 if emphasis else 1.0)
            ledger.plot(0.035, y_text, **kwargs)
            ledger.text(0.09, y_text, point.label, ha="left", va="center",
                        fontweight="bold" if emphasis else "regular")
            ledger.text(0.66, y_text, f"{point.released:,d}", ha="center", va="center")
            ledger.text(0.90, y_text, f"{point.wrong:,d}", ha="center", va="center")
            if point.risk.value is None:
                continue
            x = 100 * point.coverage.value
            y = 100 * point.risk.value
            if point.coverage.low is not None:
                duty.hlines(y, 100 * point.coverage.low, 100 * point.coverage.high, color=color, lw=0.8, zorder=3)
            if point.risk.low is not None:
                duty.vlines(x, 100 * point.risk.low, 100 * point.risk.high, color=color, lw=0.8, zorder=3)
            if emphasis:
                left, up = 100 * decision.coverage_lower_95, 100 * decision.risk_upper_95
                duty.hlines(y, left, x, color=BLUE, lw=1.5, zorder=4)
                duty.vlines(x, y, up, color=BLUE, lw=1.5, zorder=4)
                duty.plot(left, y, marker="<", color=BLUE, ms=4.8, zorder=5)
                duty.plot(x, up, marker="^", color=BLUE, ms=4.8, zorder=5)
            duty.plot(x, y, alpha=1.0, zorder=7 if emphasis else 6, **kwargs)

        ledger.text(0.0, 0.52 / ledger_height_in, f"{primary.label}: {decision.verdict}",
                    fontweight="bold", va="center")
        ledger.text(0.0, 0.32 / ledger_height_in,
                    f"95% coverage lower: {_limit(decision.coverage_lower_95, decision.coverage_target)}",
                    va="center")
        ledger.text(0.0, 0.12 / ledger_height_in,
                    f"95% risk upper: {_limit(decision.risk_upper_95, decision.risk_target)}", va="center")

        fig.text(0.124, 1.26 / height, f"b   {primary.label} minus {comparator.label}", fontweight="bold")
        diff = fig.add_axes([0.394, 0.51 / height, 0.56, 0.63 / height])
        diff.spines[["top", "right", "left"]].set_visible(False)
        diff.set_axisbelow(True)
        diff.grid(axis="x", color=GRID, lw=0.55)
        diff.axvline(0, color=MUTED, lw=0.9)
        measures = (contrast.correct, contrast.wrong, contrast.coverage)
        diff.set_yticks((0, 1, 2), ("Correct release", "Wrong release", "Any release"))
        diff.set_ylim(2.55, -0.55)
        diff.tick_params(axis="y", length=0, pad=5)
        abs_delta = max(abs(v) * 100 for measure in measures for v in measure.values())
        extent = min(100, max(1.0, ceil(abs_delta)))
        diff.xaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
        diff.set_xlim(-1.04 * extent, 1.04 * extent)
        for y, measure in enumerate(measures):
            horizontal_measure(diff, measure, y, color=INK, marker="s")
        diff.set_xlabel("Difference per attempted episode (pp)", labelpad=2.5)

        fig.text(0.623, 1 - 0.22 / height, f"{primary.attempts:,d} attempts per policy", va="center")
        write_pdf(fig, output)
