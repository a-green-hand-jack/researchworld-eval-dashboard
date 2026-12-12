"""Axis-level renderers; no study cohorts or intervals are selected here."""

from dataclasses import dataclass
from typing import Sequence

from matplotlib.ticker import MaxNLocator
import numpy as np

from .plot_primitives import BLUE, VERMILION, crossing_steps
from .traces import Trace, stack_series

# Five line styles as well as colors for a width sweep. The two principal
# treatment colors are first so a two-arm panel needs no palette substitution.
SERIES = (
    (BLUE, "-"),
    (VERMILION, "--"),
    ("#117451", ":"),
    ("#884488", "-."),
    ("#555555", (0, (4, 1, 1, 1, 1, 1))),
)


@dataclass(frozen=True)
class ClockCurve:
    label: str
    event_steps: tuple[int | None, ...]


def draw_clock_panel(ax, curves: Sequence[ClockCurve], *, horizon: int):
    """Draw empirical certified crossing fractions for a common horizon.

    Legend lists summarize exact observed numerators over valid denominators.
    The caller places the legend (e.g., an adjacent table or a reserved row).
    """
    if not 1 <= len(curves) <= len(SERIES):
        raise ValueError("clock panel requires one to five analysis cohorts")
    if len({c.label for c in curves}) != len(curves):
        raise ValueError("each clock curve needs a unique cohort label")
    for curve, (color, style) in zip(curves, SERIES):
        step = crossing_steps(curve.event_steps, horizon)
        label = f"{curve.label} ({step.n_observed}/{step.cohort_size})"
        ax.step(np.asarray(step.steps) / 1_000, 100 * step.fraction,
                where="post", linewidth=1.4, color=color, linestyle=style,
                clip_on=False, label=label)
    ax.set(xlim=(0, horizon / 1_000), ylim=(0, 100),
           xlabel="Updates (thousands)", ylabel="Runs crossing (%)")
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", color="#e1e1e1", linewidth=0.65, zorder=0)


def draw_trajectory_pair(ax_acc, ax_loss, runs: list[Trace], *, title: str):
    """Overlay every selected block and emphasize the descriptive block mean.

    Train and held-out curves use different styles and colors. This panel
    uses valid, identified runs on a common grid; missing series are not fit
    forward and are not replaced with zero. It reports no new intervals.
    """
    if not runs:
        raise ValueError("no runs selected for trajectory panel")
    run_order = sorted(runs, key=lambda t: t.block)
    x = run_order[0].step / 1_000
    for acc_or_loss, ax in (("accuracy", ax_acc), ("loss", ax_loss)):
        for stratum, label, (color, style) in zip(("train", "held"), ("Training", "Held-out"), SERIES):
            values = stack_series(run_order, acc_or_loss, stratum)
            if not np.all(np.isfinite(values)):
                raise ValueError(f"full-model {acc_or_loss} is incomplete in {title}")
            for trace in values:
                ax.plot(x, trace, color=color, alpha=0.22, linewidth=0.55, linestyle=style)
            ax.plot(x, values.mean(0), color=color, linewidth=1.55, linestyle=style, label=label)
        ax.set(xlabel="Updates (thousands)", xlim=(0, x[-1]))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax_acc.set(ylim=(0, 102), ylabel="Accuracy (%)", title=f"{title} · {len(run_order)} runs")
    loss_label = {"ce": "Cross-entropy", "mse": "Half squared error"}
    ax_loss.set(ylabel=loss_label[run_order[0].loss])
