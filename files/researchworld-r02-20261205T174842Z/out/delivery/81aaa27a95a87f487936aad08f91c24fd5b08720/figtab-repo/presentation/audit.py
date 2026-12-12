"""Reliability audit layout; inputs are analysis-owned coverage summaries."""

from dataclasses import dataclass

import matplotlib as mpl
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, PercentFormatter
import numpy as np

from .common import FULL_WIDTH_BP, FIGURE_FONT_BP, Interval, METHODS, axes_style, format_interval, save_vector


AUDIT_METHODS = ("pooled_density", "quota", "strict")
RADII = (0, 0.10, 0.30, 0.60, 1)
TARGET = 0.90
FACE_LABELS = ("Ref.", "Face 1", "Face 2", "Rare")


@dataclass(frozen=True)
class AuditRow:
    # Ref., face 1, face 2, rare at n=225 and nominal .90; independent of
    # evaluation radius. The quota policy here and in `fixed` is designed .30.
    faces: dict[str, tuple[Interval, ...]]
    # R_rho(E c) for fixed-set, predeclared evaluation radii, not E R_rho(c).
    fixed: dict[str, tuple[Interval, ...]]
    # Quota redesigned at each design radius and evaluated at that same radius.
    redesign: tuple[Interval, ...]


def _check(row):
    if set(row.faces) != set(AUDIT_METHODS) or set(row.fixed) != set(AUDIT_METHODS):
        raise ValueError("missing or unexpected audit policies")
    for group, count in ((row.faces.values(), len(FACE_LABELS)),
                         (row.fixed.values(), len(RADII)),
                         ((row.redesign,), len(RADII))):
        for vector in group:
            if len(vector) != count:
                raise ValueError("unexpected face/radius inventory")
            for observed in vector:
                if None in (observed.estimate, observed.lower, observed.upper):
                    raise ValueError("incomplete audit estimate; document missing cases before plotting")
                if not 0 <= observed.estimate <= 1 or not observed.lower <= observed.estimate <= observed.upper:
                    raise ValueError(f"invalid coverage estimate or bounds: {observed!r}")
                yield observed
    if not np.isclose(row.fixed["quota"][2].estimate, row.redesign[2].estimate, rtol=0, atol=1e-10):
        raise ValueError("the two sweeps must share the same quota policy at rho=.30")


def _draw(ax, xvalues, intervals, method, *, draw_line):
    s = METHODS[method]
    values = np.asarray([i.estimate for i in intervals])
    lo = values - np.asarray([i.lower for i in intervals])
    hi = np.asarray([i.upper for i in intervals]) - values
    ax.errorbar(xvalues, values, (lo, hi), fmt=s.marker, color=s.color,
                linestyle=s.line if draw_line else "none", markersize=4.3,
                linewidth=0.85, capsize=2, capthick=0.75, zorder=3)
    # On the shared coverage scale a sub-percent boundary interval can be
    # shorter than its point marker. Keep the bar to scale and label its
    # endpoints directly so nonobservation does not look like exact zero.
    for x, iv in zip(xvalues, intervals, strict=True):
        if iv.estimate == 0 and iv.lower == 0 < iv.upper:
            label_offset = (-34, 7) if draw_line else (-6, 11)
            ax.annotate(format_interval(iv, tex=True, digits=2) + r"\%",
                        (x, iv.upper), xytext=label_offset, textcoords="offset points",
                        ha="right", va="bottom", color=s.color, zorder=4,
                        arrowprops={"arrowstyle": "-", "linewidth": 0.6, "color": s.color})


def render_audit(diffuse, concentrated, path, *, width_bp=FULL_WIDTH_BP):
    """Show absolute and robust coverage in separate axes at native placement.

    Use a caption identifying weak support cues, single-component worlds,
    nominal 90%, 225 calibration cases, and the intervals' confidence family.
    In the fixed panels quota is designed at 0.30; in the redesign panels it
    changes with each plotted radius. Reference is the source-mixture average,
    not a fourth exact face. The dashed horizontal line is the 90% target.
    """
    rows = (diffuse, concentrated)
    intervals = [i for row in rows for i in _check(row)]
    lower = min(TARGET, *(i.lower for i in intervals))
    upper = max(TARGET, *(i.upper for i in intervals))
    # Keep the absolute level and minimum visible without forcing the y axis
    # down to zero when the question is a near-nominal coverage shortfall.
    lo, hi = min(0.87, lower), max(0.93, upper)
    span = hi - lo
    pad = max(0.012, 0.048 * span)  # room for entire endpoint markers at placed size
    lo, hi = lo - pad, hi + pad
    step = 0.05 if span <= 0.23 else (0.10 if span <= 0.56 else 0.20)
    ticks = [t for t in np.arange(0, 1 + step / 2, step) if lo <= t <= hi]
    with mpl.rc_context(axes_style(FIGURE_FONT_BP)):
        fig, axes = plt.subplots(2, 3, figsize=(width_bp / 72, 3.35),
                                 width_ratios=(1.13, 1, 1), sharey=True, layout="constrained")
        try:
            for index, (row, (face_ax, fixed_ax, new_ax)) in enumerate(zip(rows, axes)):
                for ax in (face_ax, fixed_ax, new_ax):
                    ax.set_ylim(lo, hi)
                    ax.yaxis.set_major_locator(FixedLocator(ticks))
                    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
                    ax.axhline(TARGET, color="#333333", linestyle=(0, (3, 2)), linewidth=0.7)
                    ax.grid(False, axis="x")
                for j, method in enumerate(AUDIT_METHODS):
                    _draw(face_ax, np.arange(len(FACE_LABELS)) + (j - 1) * 0.19,
                          row.faces[method], method, draw_line=False)
                    _draw(fixed_ax, RADII, row.fixed[method], method, draw_line=True)
                _draw(new_ax, RADII, row.redesign, "quota", draw_line=True)
                face_ax.set_xticks(range(len(FACE_LABELS)), FACE_LABELS)
                face_ax.set_xlim(-0.48, len(FACE_LABELS) - 0.52)
                for ax in (fixed_ax, new_ax):
                    ax.set_xlim(-0.04, 1.04)
                    ax.set_xticks((0, 0.3, 0.6, 1), ("0", ".30", ".60", "1"))
                face_ax.set_ylabel(("Diffuse", "Concentrated")[index] + "\nCoverage")
                if index == 1:
                    face_ax.set_xlabel("Reference and faces")
                    fixed_ax.set_xlabel("Evaluation radius\nFixed policy")
                    new_ax.set_xlabel("Design and evaluation radius\nQuota policy changes")
            handles = [Line2D([], [], color=METHODS[k].color, marker=METHODS[k].marker,
                              linestyle=METHODS[k].line, label=METHODS[k].label,
                              linewidth=0.85, markersize=4.3) for k in AUDIT_METHODS]
            fig.legend(handles=handles, loc="outside lower center", ncols=3, frameon=False)
            save_vector(fig, path)
        finally:
            plt.close(fig)
