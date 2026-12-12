"""Render the prespecified operational replay, after joining analysis-owned outputs.

BudgetPoint is the renderer's input interface, not an exported analysis schema.
A cohort/fit/decoder/panel and uncertainty procedure must be fixed across these
points. The caller must preserve the analysis semantics and report the exact
support, probe returns and threshold decisions alongside the plot.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import math
from pathlib import Path

from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from .style import CONTENT_FLOOR_TEX_PT, TEXTWIDTH_BP, figure_at_width, result_style, save_pdf, tex_pt_to_bp


SUPPORT_SERIES = (
    ("scored_cells", "Recorded targets", "o", "-", "#00649C"),
    ("scored_rows", "Models", "s", "--", "#8D451D"),
    ("scored_families", "Families", "^", (0, (5, 1, 1, 1)), "#242424"),
    ("scored_tasks", "Tasks", "d", ":", "#00695C"),
)


@dataclass(frozen=True)
class BudgetPoint:
    k: int
    mae: float | None  # Family-macro, in task-score points.
    matched_no_query_mae: float | None  # Same decoder, fit and residual target cells.
    simultaneous_upper: float | None  # One-sided, in the same units as MAE.
    scored_cells: int
    scored_rows: int
    scored_families: int
    scored_tasks: int


@dataclass(frozen=True)
class ModelRetentionGate:
    """Prespecified retention denominator and rule, according to the analysis.

    Fractions are per-budget scorable models / eligible models as aggregated by
    analysis, in budget order. They need not equal scored rows / scored at k=0.
    """

    fractions: Sequence[float]
    minimum: float


def _validate(points: Sequence[BudgetPoint]) -> None:
    ks = [p.k for p in points]
    if not ks or ks[0] != 0 or ks != sorted(set(ks)) or any(k != int(k) for k in ks):
        raise ValueError("budget points must be in strictly increasing integer order from k=0")
    if points[0].mae is None or points[0].matched_no_query_mae is None:
        raise ValueError("a scored k=0 is required to normalize coverage")
    if not math.isclose(points[0].mae, points[0].matched_no_query_mae, rel_tol=1e-9):
        raise ValueError("the k=0 replay must equal its matched no-query reference")
    for p in points:
        support = [getattr(p, s[0]) for s in SUPPORT_SERIES]
        if any(n < 0 or n != int(n) for n in support):
            raise ValueError(f"k={p.k}: expected nonnegative whole coverage counts")
        if p.scored_cells < max(support[1:]):
            raise ValueError(f"k={p.k}: population count exceeds the number of recorded cells")
        if p.scored_rows < p.scored_families:
            raise ValueError(f"k={p.k}: family count exceeds row count")
        if p.scored_cells and any(n == 0 for n in support):
            raise ValueError(f"k={p.k}: recorded cells have empty population support")
        if p.mae is not None and not p.scored_cells:
            raise ValueError(f"k={p.k}: cannot show MAE without recorded targets")
        if (p.mae is None) != (p.matched_no_query_mae is None):
            raise ValueError(f"k={p.k}: error and its same-target reference must be paired")
        if p.mae is None and p.simultaneous_upper is not None:
            raise ValueError(f"k={p.k}: cannot show an upper band without MAE")
        for value in (p.mae, p.matched_no_query_mae, p.simultaneous_upper):
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"k={p.k}: invalid error or upper bound")


def _available(points, field):
    # A missing estimate breaks the line; it is not a zero or interpolated value.
    return [math.nan if getattr(p, field) is None else getattr(p, field) for p in points]


def _every_budget_or_subset(ks):
    if len(ks) <= 10:
        return ks
    # Space labels over observed budgets only, preserving both endpoints.
    return [ks[i * (len(ks) - 1) // 9] for i in range(10)]


def render_budget(
    points: Sequence[BudgetPoint], output: Path, *, model_gate: ModelRetentionGate | None = None,
    qualifying_budgets: Sequence[int] = (),
) -> None:
    """Make an exact-width PDF; missing or unscorable budgets remain visible."""
    _validate(points)
    if model_gate is not None and (
        len(model_gate.fractions) != len(points)
        or not 0 < model_gate.minimum <= 1
        or any(not 0 <= f <= 1 for f in model_gate.fractions)
    ):
        raise ValueError("model gate requires a valid fraction per budget and a threshold in (0,1]")
    ks = [p.k for p in points]
    passing = [p for p in points if p.k in qualifying_budgets]
    if set(qualifying_budgets) != {p.k for p in passing} or any(p.simultaneous_upper is None for p in passing):
        raise ValueError("a qualifying budget must have an analysis-supplied upper bound at a tested k")
    with result_style(min_font_bp=tex_pt_to_bp(CONTENT_FLOOR_TEX_PT)):
        fig = figure_at_width(TEXTWIDTH_BP, 255)
        top, bottom = fig.subplots(2, 1, sharex=True, height_ratios=(1.65, 1))

        top.plot(ks, _available(points, "matched_no_query_mae"), linestyle="--", marker="x",
                 markersize=4, color="#494949", label="No probes, matched targets", zorder=3)
        top.plot(ks, _available(points, "simultaneous_upper"), linestyle="-.", marker="_",
                 markersize=6, color="#8D451D", label="Simultaneous 95% upper band", zorder=4)
        top.plot(ks, _available(points, "mae"), marker="o", markersize=4, color="#00649C",
                 label="Panel", zorder=5)
        top.plot([], [], linestyle=":", color="#595959", label="2- and 5-point tolerances")
        for threshold in (2, 5):
            top.axhline(threshold, color="#595959", linestyle=":", linewidth=0.8, zorder=2)
        if passing:
            top.scatter([p.k for p in passing], [p.simultaneous_upper for p in passing],
                        marker="D", s=27, color="#8D451D", edgecolors="white", linewidths=0.6,
                        label="First qualifying k", zorder=6)
        top.set(ylabel="MAE (score points)", ylim=(0, None))
        # Give the explicit tolerance ticks enough room at final height. In
        # particular, do not place an automatic tick at 6 just above 5.
        error_ticks = [0, 2, 5]
        for tick in top.get_yticks():
            if error_ticks[-1] + 2 <= tick <= top.get_ylim()[1]:
                error_ticks.append(tick)
        top.set_yticks(error_ticks)
        top.set_title("Error on recorded unqueried targets", loc="left")

        # Ring a point without a band; a baseline cross means no paired estimate.
        no_band = [p for p in points if p.mae is not None and p.simultaneous_upper is None]
        undefined = [p for p in points if p.mae is None]
        if no_band:
            top.scatter([p.k for p in no_band], [p.mae for p in no_band], s=54,
                        facecolors="none", edgecolors="#00649C", label="Band unavailable",
                        zorder=6)
        handles, labels = top.get_legend_handles_labels()
        if undefined:
            top.plot([p.k for p in undefined], [0.025] * len(undefined), marker="+",
                     transform=top.get_xaxis_transform(), linestyle="none", color="#242424")
            handles.append(Line2D([], [], linestyle="none", marker="+", color="#242424"))
            labels.append("MAE undefined")
        fig.legend(handles, labels, loc="outside upper center", ncols=2)

        for key, label, marker, line, color in SUPPORT_SERIES:
            count_at_zero = getattr(points[0], key)
            if key == "scored_rows" and model_gate is not None:
                label = "Scored eligible models"
                pct = [100 * f for f in model_gate.fractions]
            else:
                pct = [100 * getattr(p, key) / count_at_zero for p in points]
            bottom.plot(ks, pct, marker=marker, linestyle=line, linewidth=1.0,
                        markersize=4, markerfacecolor="none", color=color, label=label)
        if model_gate is not None:
            gate_pct = 100 * model_gate.minimum
            bottom.axhline(gate_pct, color="#595959", linestyle=(0, (1, 2)), linewidth=0.8,
                           zorder=2, label=f"Model threshold ({gate_pct:g}%)")
        bottom.set(ylabel="Support retained", xlabel="Attempted tasks (k)",
                   ylim=(0, None), yticks=(0, 50, 100), xticks=_every_budget_or_subset(ks))
        bottom.set_title("Remaining scoring support", loc="left")
        bottom.yaxis.set_major_formatter(PercentFormatter())
        handles, labels = bottom.get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncols=3 if model_gate else 4,
                   columnspacing=1.2, handlelength=2.0)
        for ax in (top, bottom):
            ax.grid(axis="y")
        save_pdf(fig, output)
