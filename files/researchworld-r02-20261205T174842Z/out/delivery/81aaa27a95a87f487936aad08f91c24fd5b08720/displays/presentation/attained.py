"""Render attained coverage versus burden without solving or interpolating an LP."""

from dataclasses import dataclass

import matplotlib as mpl
from matplotlib import patheffects, pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, PercentFormatter
import numpy as np

from .common import FULL_WIDTH_BP, FIGURE_FONT_BP, Interval, METHODS, ORACLES, axes_style, save_vector


NOMINAL_GRID = (0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96)
GRID_METHODS = ("quota", "strict", "raw_union", "offset_union", "pooled_density", "pooled_tv")
CURVE_METHODS = GRID_METHODS[:4]
BAND_METHODS = ("quota", "offset_union")
PRIMARY_REQUIREMENT = 0.90


@dataclass(frozen=True)
class GridPoint:
    nominal: float
    achieved: Interval
    burden: Interval


@dataclass(frozen=True)
class EnvelopePoint:
    achieved_target: float
    burden: Interval


@dataclass(frozen=True)
class AttainedCell:
    points: dict[str, tuple[GridPoint, ...]]
    # At the independently fixed ρ=.30 evaluand. An envelope is evaluated at a
    # target (constraint ≥ r); its x coordinate is not an estimate of coverage.
    curves: dict[str, tuple[EnvelopePoint, ...]]
    oracles: dict[str, tuple[EnvelopePoint, ...]]
    # Optional benchmark at the single prespecified nominal setting.
    two_stage: GridPoint | None = None


def _estimate(iv):
    if iv.estimate is not None and not 0 <= iv.estimate <= 1:
        raise ValueError(f"invalid probability-level estimate {iv.estimate!r}")
    return np.nan if iv.estimate is None else iv.estimate


def _draw_grid(ax, method, points, expected):
    if tuple(p.nominal for p in points) != expected:
        raise ValueError(f"{method}: missing, unexpected or misordered nominal policies")
    s = METHODS[method]
    for p in points:
        x, y = _estimate(p.achieved), _estimate(p.burden)
        if np.isnan([x, y]).any():
            raise ValueError(f"{method}: missing unmixed point; account for it before plotting")
        ax.plot(x, y, s.marker, color=s.color, markersize=4, markeredgewidth=0.95, zorder=4)
        if p.nominal == 0.90:
            ax.plot(x, y, "o", markerfacecolor="none", markeredgecolor="#303030",
                    markeredgewidth=0.65, markersize=7.6, zorder=5)


def _draw_curve(ax, method, curve, styles, *, band):
    x = np.asarray([p.achieved_target for p in curve])
    if (not len(x) or not np.isfinite(x).all() or not ((0 <= x) & (x <= 1)).all()
            or not (np.diff(x) > 0).all()):
        raise ValueError(f"{method}: envelope target grid must be increasing in [0, 1]")
    s = styles[method]
    y = np.asarray([_estimate(p.burden) for p in curve])
    # NaN breaks the line. Never join endpoints across unverified or infeasible
    # targets; the adapter must pass an explicit row for each evaluated target.
    ax.plot(x, y, linestyle=s.line, color=s.color, linewidth=0.95, zorder=3)
    if band:
        lo = np.asarray([np.nan if p.burden.lower is None else p.burden.lower for p in curve])
        hi = np.asarray([np.nan if p.burden.upper is None else p.burden.upper for p in curve])
        ax.fill_between(x, lo, hi, color=s.color, alpha=0.19, linewidth=0, zorder=1)


def _draw_oracle_check(ax, method, curve):
    at_target = [p.burden for p in curve if np.isclose(p.achieved_target, PRIMARY_REQUIREMENT,
                                                     rtol=0, atol=1e-12)]
    if len(at_target) != 1:
        raise ValueError(f"{method}: missing or duplicate oracle check at requirement .90")
    iv = at_target[0]
    if None in (iv.estimate, iv.lower, iv.upper) or not iv.lower <= iv.estimate <= iv.upper:
        raise ValueError(f"{method}: missing or invalid .90 oracle numerical-error bounds")
    s = ORACLES[method]
    _, caps, stems = ax.errorbar(PRIMARY_REQUIREMENT, iv.estimate,
                                 yerr=[[iv.estimate - iv.lower], [iv.upper - iv.estimate]],
                                 fmt="none", color=s.color, capsize=2.4, capthick=0.7,
                                 linewidth=0.7, zorder=6)
    # Keep the narrow numerical interval visible against neighboring fitted
    # curves and nominal rings, without moving it away from requirement .90.
    for artist in (*caps, *stems):
        artist.set_path_effects([patheffects.withStroke(linewidth=1.45, foreground="white")])


def _inventory(cell):
    if set(cell.points) != set(GRID_METHODS):
        raise ValueError("unexpected measured policy inventory")
    if not set(CURVE_METHODS) <= set(cell.curves) <= set(GRID_METHODS):
        raise ValueError("needed estimated envelopes are absent")
    if set(cell.oracles) != set(ORACLES):
        raise ValueError("known-density references are absent or unknown")


def render_attained(cells, path, *, width_bp=FULL_WIDTH_BP):
    """Render the four predeclared weak-cue cells at common axes.

    `cells` maps (rare_shape, n_cal) to AttainedCell. The point clouds and
    estimates must be verified production artifacts, not planning numbers.
    Confirmed pairwise gaps and support flags go in a numerical companion
    (not inferred by looking at overlaid marginal bands). Envelopes, per-point
    nominal levels and all uncertainty are available in the appendix ledger.
    """
    order = (("diffuse", 225), ("diffuse", 800), ("concentrated", 225), ("concentrated", 800))
    if set(cells) != set(order):
        raise ValueError("attained comparison requires all four primary cells")
    with mpl.rc_context(axes_style(FIGURE_FONT_BP)):
        fig, axes = plt.subplots(2, 2, figsize=(width_bp / 72, 3.65),
                                 layout="constrained", sharex=True, sharey=True)
        try:
            has_two_stage = False
            for i, (key, ax) in enumerate(zip(order, axes.flat)):
                cell = cells[key]
                _inventory(cell)
                for kind, curve in cell.oracles.items():
                    _draw_curve(ax, kind, curve, ORACLES, band=False)
                    _draw_oracle_check(ax, kind, curve)
                for method in CURVE_METHODS:
                    _draw_curve(ax, method, cell.curves[method], METHODS, band=method in BAND_METHODS)
                for method, points in cell.points.items():
                    _draw_grid(ax, method, points, NOMINAL_GRID)
                if cell.two_stage is not None:
                    has_two_stage = True
                    _draw_grid(ax, "two_stage", (cell.two_stage,), (0.90,))
                ax.axvline(PRIMARY_REQUIREMENT, color="#444444", linewidth=0.65,
                           linestyle=(0, (2, 2)), zorder=2)
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.set_title(f"({chr(97 + i)}) {key[0].capitalize()}, {key[1]} calibration cases", loc="left")
                if i % 2 == 0:
                    ax.set_ylabel("Equal-face burden")
                if i >= 2:
                    ax.set_xlabel("Worst-mixture coverage:\nachieved (points), required (curves)")
            lo, hi = axes[0, 0].get_xlim()
            ticks = [v for v in (0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 1.00) if lo <= v <= hi]
            if len(ticks) >= 3:
                axes[0, 0].xaxis.set_major_locator(FixedLocator(ticks))
            methods = GRID_METHODS + (("two_stage",) if has_two_stage else ())
            handles = [Line2D([], [], color=METHODS[k].color, marker=METHODS[k].marker,
                              linestyle=METHODS[k].line if k in CURVE_METHODS else "none",
                              linewidth=0.95, markersize=4, label=METHODS[k].label) for k in methods]
            handles += [Line2D([], [], color=s.color, linestyle=s.line, linewidth=0.95, label=s.label)
                        for s in ORACLES.values()]
            handles.append(Line2D([], [], marker="o", markerfacecolor="none", markeredgecolor="#303030",
                                  markeredgewidth=0.65, markersize=7.6, linestyle="none", label="Nominal 90%"))
            fig.legend(handles=handles, loc="outside lower center", ncols=3, frameon=False,
                       columnspacing=1.15, handlelength=2.1)
            save_vector(fig, path)
        finally:
            plt.close(fig)
