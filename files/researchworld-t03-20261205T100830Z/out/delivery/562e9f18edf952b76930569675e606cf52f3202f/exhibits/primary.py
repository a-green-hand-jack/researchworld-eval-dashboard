"""Primary figure layouts for normalized, measured estimates (no statistical fits)."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
import math

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, NullLocator, PercentFormatter, StrMethodFormatter
import numpy as np

from display import COLORS, Estimate, figure_style, format_value, point_interval, save_pdf

WIDTH = 5.5  # inches at NeurIPS text width, no shrink at inclusion
TYPE = 8.5  # PDF points; keep above the placed 8 pt floor even with TeX/PDF conversion


@dataclass(frozen=True)
class Style:
    label: str
    color: str
    marker: str
    line: str


ESTIMATORS = {
    "kernel": Style("Dense KernelSHAP", COLORS["blue"], "o", "-"),
    "permutation": Style("Paired permutation", COLORS["orange"], "^", "--"),
    "leverage": Style("Leverage SHAP", COLORS["green"], "s", "-."),
}
SELECTORS = {
    "margin": Style("Margin", COLORS["blue"], "o", "-"),
    "split_score": Style("Split score", COLORS["orange"], "^", "--"),
    "split_agreement": Style("Split agreement", COLORS["green"], "s", "-."),
}


@dataclass(frozen=True)
class Fidelity:
    estimator: str
    cap: int
    risk: Estimate
    coverage: Estimate


@dataclass(frozen=True)
class FidelityPanel:
    label: str
    anchor_cap: int | None
    results: Sequence[Fidelity]


@dataclass(frozen=True)
class RerunPanel:
    label: str
    agreement: Estimate
    wrong_incidence: Estimate
    wrong_given_agree: Estimate
    one_call_risk: Estimate


@dataclass(frozen=True)
class CurvePoint:
    coverage: float  # achieved, on the all-episode denominator
    risk: Estimate
    operating_point: str | None = None  # "50%", "80%", "accept-all", or None


@dataclass(frozen=True)
class SelectorPanel:
    label: str
    curves: dict[str, Sequence[CurvePoint]]
    difference_50: Estimate  # split score minus margin (same vector); fractions


def _bounds(result: Estimate) -> list[float]:
    return [x for x in (result.point, result.low, result.high) if x is not None]


def _rate_limits(results: Sequence[Estimate], *, minimum_top: float = 0.05,
                 headroom: float = 0.12) -> tuple[float, float]:
    values = [x for r in results for x in _bounds(r)]
    if any(not 0 <= x <= 1 for x in values):
        raise ValueError("rates and rate endpoints must be given as fractions in [0, 1]")
    top = max(minimum_top, max(values, default=0))
    return 0, min(1.007, (1 + headroom) * top)


def _coverage_limits(results: Sequence[Estimate]) -> tuple[float, float]:
    values = [x for r in results for x in _bounds(r)]
    if any(not 0 <= x <= 1 for x in values):
        raise ValueError("coverage endpoints must be given as fractions in [0, 1]")
    # Use a percentage-point boundary to resolve high-coverage technical losses.
    low = min(0.99, math.floor(min(values, default=1.0) * 100 + 1e-12) / 100)
    return low, 1 + max(0.0006, 0.06 * (1 - low))


def _legend(fig: Figure, styles: dict[str, Style], keys: Sequence[str], *, y: float) -> None:
    handles = [Line2D([], [], color=styles[key].color, marker=styles[key].marker,
                      linestyle=styles[key].line, lw=1.15, ms=4, label=styles[key].label)
               for key in keys]
    fig.legend(handles=handles, ncol=len(handles), loc="center", bbox_to_anchor=(0.5, y),
               frameon=False, columnspacing=1.25, handlelength=2.0)


def _rate_axis(ax, axis: str, limits: tuple[float, float], *, ticks: int = 4) -> None:
    if axis == "y":
        ax.set_ylim(*limits)
        target = ax.yaxis
    else:
        ax.set_xlim(*limits)
        target = ax.xaxis
    target.set_major_locator(MaxNLocator(nbins=ticks, min_n_ticks=3))
    # Explicit decimals for ranges below 1 percentage point.
    span = limits[1] - limits[0]
    target.set_major_formatter(PercentFormatter(1, decimals=max(0, math.ceil(-math.log10(span)) - 1)))
    ax.grid(axis=axis, color="#DADADA")


def _line(ax, xs, estimates: Sequence[Estimate], style: Style, *, markers: bool,
          whiskers: Sequence[int]) -> None:
    yy = np.array([e.point if e.point is not None else np.nan for e in estimates])
    ax.plot(xs, yy, linestyle=style.line, color=style.color, lw=1.1, zorder=2,
            marker=style.marker if markers else None, ms=3.5, clip_on=False)
    for k in whiskers:
        e = estimates[k]
        if (e.low is None) != (e.high is None):
            raise ValueError("plot requires two-sided intervals, not a directional bound")
        if e.low is not None:
            ax.vlines(xs[k], e.low, e.high, lw=0.85, color=style.color, zorder=2, clip_on=False)
        if not markers and e.point is not None:
            ax.plot(xs[k], e.point, linestyle="none", marker=style.marker,
                    ms=3.5, color=style.color, zorder=3, clip_on=False)


def fidelity_figure(panels: Sequence[FidelityPanel], destination: Path) -> None:
    """Risk among displays and coverage among episodes; up to three named fits per page."""
    if not 1 <= len(panels) <= 3 or any(not p.results for p in panels):
        raise ValueError("expected one to three nonempty panel inputs")
    with mpl.rc_context(figure_style(TYPE)):
        fig = Figure(figsize=(WIDTH, 2.9))
        axes = fig.subplots(2, len(panels), squeeze=False, height_ratios=[1.5, 1])
        fig.subplots_adjust(left=0.146, right=0.98, top=0.90, bottom=0.25, hspace=0.19, wspace=0.16)
        risk_range = _rate_limits([r.risk for p in panels for r in p.results])
        coverage_range = _coverage_limits([r.coverage for p in panels for r in p.results])
        for i, pane in enumerate(panels):
            risks, coverage = axes[:, i]
            risks.set_title(pane.label, weight="bold", fontsize=TYPE if len(panels) == 3 else TYPE + 0.5)
            caps = sorted({r.cap for r in pane.results})
            values = {(r.estimator, r.cap): r for r in pane.results}
            if len(values) != len(pane.results):
                raise ValueError(f"duplicate fidelity estimate in {pane.label}")
            if (set(key for key, _ in values) - ESTIMATORS.keys()) or min(caps) <= 0:
                raise ValueError(f"unknown estimator or invalid row cap in {pane.label}")
            if pane.anchor_cap is not None and pane.anchor_cap not in caps:
                raise ValueError(f"marked anchor cap is absent from {pane.label}")
            for ax, field, limits in ((risks, "risk", risk_range),
                                      (coverage, "coverage", coverage_range)):
                ax.set_xscale("log")
                # Symmetric small shifts on the logarithmic axis keep coincident whiskers visible.
                for j, (key, style) in enumerate(ESTIMATORS.items()):
                    estimates = [getattr(values[key, cap], field) if (key, cap) in values
                                 else Estimate(None) for cap in caps]
                    x = np.asarray(caps) * math.exp((j - 1) * 0.045)
                    _line(ax, x, estimates, style, markers=True, whiskers=range(len(caps)))
                ax.set_xlim(caps[0] / 1.35, caps[-1] * 1.35)
                ax.set_xticks(caps)
                ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.xaxis.set_minor_locator(NullLocator())
                ax.tick_params(axis="x", bottom=field == "coverage", labelbottom=field == "coverage")
                ax.tick_params(axis="y", labelleft=i == 0)
                _rate_axis(ax, "y", limits, ticks=4 if field == "risk" else 2)
                if pane.anchor_cap is not None:
                    ax.axvline(pane.anchor_cap, color="#888888", lw=0.75, alpha=0.8, zorder=1)
            risks.axhline(0.05, linestyle=":", color="#555555", lw=0.8, zorder=1)
        axes[0, 0].set_ylabel("Strict display risk")
        axes[1, 0].set_ylabel("Coverage")
        fig.text(0.56, 0.126, "Hard cap (scored rows per call)", ha="center", va="center")
        keys = [k for k in ESTIMATORS if any(r.estimator == k for p in panels for r in p.results)]
        _legend(fig, ESTIMATORS, keys, y=0.044)
        save_pdf(fig, destination)
        fig.clear()


def _interval_text(e: Estimate, *, unit, places: int, signed: bool = False) -> str:
    f = lambda v: format_value(v, unit=unit, places=places, signed=signed)
    if e.point is None:
        return "not estimable"
    if (e.high is None) != (e.low is None):
        raise ValueError("numeric annotations require two-sided intervals")
    return f"{f(e.point)} [{f(e.low)}, {f(e.high)}]" if e.low is not None else f(e.point)


def rerun_figure(panels: Sequence[RerunPanel], destination: Path) -> None:
    """Adjacent rates with explicit denominators; agreement itself is separately annotated."""
    if len(panels) != 2:
        raise ValueError("expected exactly two prespecified rerun anchor cells")
    fields = ("one_call_risk", "wrong_incidence", "wrong_given_agree")
    limits = _rate_limits([getattr(p, f) for p in panels for f in fields], minimum_top=0.015)
    with mpl.rc_context(figure_style(TYPE)):
        fig = Figure(figsize=(WIDTH, 2.2))
        axes = fig.subplots(1, 2, sharex=True, sharey=True)
        fig.subplots_adjust(left=0.34, right=0.975, top=0.71, bottom=0.26, wspace=0.2)
        for i, (ax, pane) in enumerate(zip(axes, panels)):
            ax.text(0.5, 1.43, pane.label, transform=ax.transAxes, ha="center", va="center",
                    weight="bold", fontsize=TYPE + 0.5)
            ax.text(0.5, 1.13, f"Agreement / all pairs (%)\n{_interval_text(pane.agreement, unit='percent', places=1)}",
                    transform=ax.transAxes, ha="center", va="center", linespacing=1.10)
            for y, field, color, marker in zip((2, 1, 0), fields, ("blue", "orange", "orange"), ("o", "s", "D")):
                point_interval(ax, y, getattr(pane, field), color=COLORS[color], marker=marker)
            ax.set_ylim(-0.47, 2.47)
            ax.set_yticks([0, 1, 2], ["Wrong / agreeing pairs", "Wrong agreement / all pairs",
                                     "Wrong / single-call displays"])
            ax.tick_params(axis="y", length=0, labelleft=i == 0)
            _rate_axis(ax, "x", limits, ticks=3)
        fig.text(0.65, 0.075, "Observed error rate", ha="center", va="center")
        save_pdf(fig, destination)
        fig.clear()


def selector_figure(panels: Sequence[SelectorPanel], destination: Path) -> None:
    """Same-output risk–coverage, including the paired contrast at 50% coverage."""
    if len(panels) != 2 or any(not p.curves for p in panels):
        raise ValueError("expected two nonempty selection anchor inputs")
    limits = _rate_limits([point.risk for p in panels for series in p.curves.values()
                           for point in series], minimum_top=0.015)
    valid_coverages = [x.coverage for p in panels for s in p.curves.values() for x in s if x.risk.point is not None]
    if any(not 0 < c <= 1 for c in valid_coverages):
        raise ValueError("coverage must be a positive fraction for points with defined risk")
    left = min(0.5, min(valid_coverages, default=0.5))
    xmax = max(0.5, max(valid_coverages, default=1.0))
    with mpl.rc_context(figure_style(TYPE)):
        fig = Figure(figsize=(WIDTH, 2.62))
        axes = fig.subplots(1, 2, sharex=True, sharey=True)
        fig.subplots_adjust(left=0.145, right=0.974, top=0.90, bottom=0.37, wspace=0.16)
        for i, (ax, pane) in enumerate(zip(axes, panels)):
            ax.set_title(pane.label, weight="bold")
            native = set()
            for key, points in pane.curves.items():
                style = SELECTORS[key]
                points = sorted(points, key=lambda p: p.coverage)
                shown = [j for j, p in enumerate(points) if p.operating_point in {"50%", "80%", "accept-all"}]
                native.update((p.coverage, p.risk.point) for p in points
                              if p.operating_point == "accept-all" and p.risk.point is not None)
                _line(ax, [p.coverage for p in points], [p.risk for p in points], style,
                      markers=False, whiskers=shown)
            for coverage, risk in sorted(native):
                ax.plot(coverage, risk, marker="o", ls="none", ms=6, mfc="none", mec=COLORS["ink"],
                        mew=0.75, zorder=4, clip_on=False)
            ax.axvline(0.5, linestyle=":", color="#606060", lw=0.8, zorder=1)
            _rate_axis(ax, "y", limits)
            ax.tick_params(axis="y", labelleft=i == 0)
            xlim = (max(0, left - 0.035), min(1.04, xmax + 0.04))
            ax.set_xlim(*xlim)
            ax.set_xticks([x for x in (0, 0.25, 0.50, 0.65, 0.80, 1.00) if xlim[0] <= x <= xlim[1]])
            ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.text(0.5, -0.36, _interval_text(pane.difference_50, unit="pp", places=2, signed=True),
                    transform=ax.transAxes, ha="center", va="center")
        axes[0].set_ylabel("Strict display risk")
        fig.text(0.56, 0.236, "Coverage of scheduled episodes", ha="center", va="center")
        fig.text(0.56, 0.112, "At 50% coverage: split score − margin (percentage points)",
                 ha="center", va="center")
        keys = [key for key in SELECTORS if any(key in pane.curves for pane in panels)]
        _legend(fig, SELECTORS, keys, y=0.041)
        save_pdf(fig, destination)
        fig.clear()
