"""Render validated display rows; this module does not estimate effects or intervals."""

from dataclasses import dataclass
import math
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from style import BLUE, GRAY, INK, PALE, TEXT_WIDTH_IN, VERMILION, plot_style, save_pdf


@dataclass(frozen=True)
class Effect:
    label: str
    value: float
    low: float | None
    high: float | None

    def __post_init__(self):
        if not self.label.strip() or not math.isfinite(self.value):
            raise ValueError(f"invalid effect label or point estimate: {self}")
        if (self.low is None) != (self.high is None):
            raise ValueError(f"need both or neither interval endpoint: {self}")
        if self.low is not None and not (math.isfinite(self.low) and math.isfinite(self.high) and self.low <= self.high):
            raise ValueError(f"invalid interval: {self}")


@dataclass(frozen=True)
class BudgetPoint:
    k: int
    mae: float | None
    simultaneous_upper: float | None
    same_targets_no_query: float | None

    def __post_init__(self):
        if type(self.k) is not int or self.k < 0:
            raise ValueError(f"invalid attempted budget: {self.k}")
        if self.mae is None and (self.simultaneous_upper is not None or self.same_targets_no_query is not None):
            raise ValueError(f"unscorable budget with another series present: {self}")
        for name in ("mae", "simultaneous_upper", "same_targets_no_query"):
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"invalid absolute quantity: {name}={value}")
        if self.k == 0 and self.same_targets_no_query is not None:
            if not math.isclose(self.mae, self.same_targets_no_query, abs_tol=1e-8):
                raise ValueError("at k=0 the policy and matched no-query estimate must agree")


def format_point(value: float, digits: int = 2) -> str:
    """Suppress negative zero; never use formatted values for a decision."""
    return f"{round(value, digits) + 0.0:.{digits}f}".replace("-", "−")


def format_nonzero_point(value: float) -> str:
    """Give near-zero signed values sufficient precision to keep their sign visible."""
    digits = 2
    while digits < 6 and value != 0 and round(value, digits) == 0:
        digits += 1
    return format_point(value, digits)


def draw_effects(
    effects: list[Effect], output: Path, *, xlabel: str, practical_margin: float | None = None,
) -> None:
    """Dot/interval estimates, without conflating a missing interval with zero width."""
    if not effects or len({e.label for e in effects}) != len(effects):
        raise ValueError("need nonempty, unique effect labels")
    if practical_margin is not None and (not math.isfinite(practical_margin) or practical_margin <= 0):
        raise ValueError("practical_margin must be positive and finite")
    with plot_style():
        figure = Figure(figsize=(TEXT_WIDTH_IN, 0.96 + 0.29 * len(effects)))
        figure.get_layout_engine().set(w_pad=5 / 72)
        ax, notes = figure.subplots(1, 2, sharey=True, width_ratios=(2.15, 1.22))
        notes.set_axis_off()
        if practical_margin is not None:
            ax.axvspan(-practical_margin, practical_margin, color=PALE, zorder=0)
        ax.axvline(0, color=GRAY, linewidth=0.85, linestyle="--", zorder=1)
        yy = list(range(len(effects)))[::-1]
        ax.set_yticks(yy, [e.label for e in effects])
        ax.set_ylim(-0.56, yy[0] + 0.56)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.set_xlabel(xlabel)
        ax.margins(x=0.09)
        for y, effect in zip(yy, effects, strict=True):
            if effect.low is None:
                text = f"{format_nonzero_point(effect.value)} (no interval)"
            else:
                ax.hlines(y, effect.low, effect.high, linewidth=1.35, color=BLUE, zorder=2)
                ax.vlines([effect.low, effect.high], y - 0.095, y + 0.095, linewidth=1.0, color=BLUE, zorder=2)
                interval = f"{format_nonzero_point(effect.low)}, {format_nonzero_point(effect.high)}"
                text = f"{format_nonzero_point(effect.value)} [{interval}]"
            ax.plot(effect.value, y, marker="o", color=INK, zorder=3)
            notes.text(1, y, text, ha="right", va="center", transform=notes.get_yaxis_transform())
        if practical_margin is not None:
            lower, upper = ax.get_xlim()
            if max(abs(lower), abs(upper)) < 1.65 * practical_margin:
                ax.set_xticks([practical_margin * ratio for ratio in (-1, -.5, 0, .5, 1)])
        save_pdf(figure, output)


def draw_budget(
    points: list[BudgetPoint], output: Path, *, tolerances: tuple[float, ...],
    ylabel: str = "Group-macro MAE (points)",
) -> None:
    """Single-panel operational loss. A gap means undefined or unavailable."""
    ks = [p.k for p in points]
    if not ks or ks[0] != 0 or ks != sorted(set(ks)) or not any(p.mae is not None for p in points):
        raise ValueError("need distinct rising tested budgets from k=0 and at least one scorable estimate")
    if any(not math.isfinite(y) or y <= 0 for y in tolerances):
        raise ValueError("tolerances must be positive and finite")
    with plot_style():
        figure = Figure(figsize=(TEXT_WIDTH_IN, 2.35))
        ax = figure.subplots()
        for tolerance in tolerances:
            ax.axhline(tolerance, linewidth=0.8, color=GRAY, linestyle=(0, (1, 3)), zorder=1)
        for attribute, label, marker, color, ls in (
            ("mae", "Panel MAE", "o", BLUE, "-"),
            ("simultaneous_upper", "Simultaneous upper bound", "none", BLUE, "--"),
            ("same_targets_no_query", "No query, same targets", "s", VERMILION, "-."),
        ):
            values = [getattr(p, attribute) for p in points]
            if any(v is not None for v in values):
                ax.plot(ks, [math.nan if v is None else v for v in values], label=label, marker=marker,
                        markerfacecolor="none" if attribute == "same_targets_no_query" else color,
                        color=color, linestyle=ls, zorder=2)
        ax.set_xticks(ks)
        ax.set_xlabel("Attempted tasks, k")
        ax.set_ylabel(ylabel)
        ax.set_ylim(bottom=0)
        hi = ax.get_ylim()[1]
        # Label tolerance guides when they fit; do not keep a nearly overlapping y tick.
        tolerances = sorted(set(tolerances))
        if all(b - a >= hi / 12 for a, b in zip(tolerances, tolerances[1:])):
            ticks = MaxNLocator(nbins=5).tick_values(0, hi)
            keep = [v for v in ticks if 0 <= v <= hi and all(abs(v - t) >= hi / 12 for t in tolerances)]
            ax.set_yticks(sorted(set(keep) | set(tolerances)))
        else:
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        figure.legend(loc="outside upper center", ncols=3, columnspacing=1.1, handlelength=2.0)
        save_pdf(figure, output)


def draw_controlled_curves(ks, values, output: Path, *, blocked_label: str) -> None:
    """Matched-target absolute errors; values are keyed by (outer split, selector)."""
    with plot_style():
        figure = Figure(figsize=(TEXT_WIDTH_IN, 2.2))
        axes = figure.subplots(1, 2, sharex=True, sharey=True)
        for ax, scheme, title in zip(axes, ("row", "blocked"), ("Row held out", blocked_label), strict=True):
            for method, label, color, marker, line in (
                ("random", "Random", VERMILION, "s", "--"), ("pooled", "Pooled", BLUE, "o", "-"),
            ):
                ax.plot(ks, values[scheme, method], label=label, color=color, marker=marker, linestyle=line)
            ax.set_title(title)
            ax.set_xticks(ks)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
        axes[0].set_ylabel("Group-macro MAE (points)")
        axes[0].set_ylim(bottom=0)
        figure.supxlabel("Attempted tasks, k", fontsize=10)
        handles, labels = axes[0].get_legend_handles_labels()
        figure.legend(handles, labels, loc="outside upper center", ncols=2)
        save_pdf(figure, output)


def draw_gain(fitted, realized, output: Path) -> None:
    """Each point represents the same observed cases in one held-out group."""
    if len(fitted) != len(realized) or len(fitted) == 0:
        raise ValueError("gain plot needs nonempty paired values")
    colors_and_markers = ((VERMILION, "v"), (BLUE, "o"))
    with plot_style():
        figure = Figure(figsize=(TEXT_WIDTH_IN, 2.2))
        ax = figure.subplots()
        ax.axhline(0, color=GRAY, linestyle="--", zorder=1)
        for positive, (color, marker) in enumerate(colors_and_markers):
            points = [(x, y) for x, y in zip(fitted, realized, strict=True) if (y >= 0) == bool(positive)]
            if points:
                xs, ys = zip(*points, strict=True)
                ax.scatter(xs, ys, s=20, linewidth=0.45, edgecolor="white", color=color, marker=marker, zorder=2)
        ax.set_xlabel("Fitted variance reduction (points²)")
        ax.set_ylabel("Realized gain (points²)")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.set_xlim(left=max(0, ax.get_xlim()[0]))
        save_pdf(figure, output)
