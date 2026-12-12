"""Display geometry for the matched fixed-rule comparisons.

Inputs are analysis-owned rates, intervals, and paired contrasts. There is no
statistical estimation here. Values are probability fractions, not percentages.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence

from display_style import AUDITS, FULL_WIDTH_IN, display_context, save_vector
from display_values import Estimate
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, PercentFormatter, ScalarFormatter


MATCHED = "full_count_matched"
FIXED_STYLES = {**AUDITS, MATCHED: ("Full-count (matched)", "#006648", "v")}
ANCHOR_METHODS = ("directional", "box", "full_count", MATCHED)
DEPTH_METHODS = ("directional", "full_count", "latent_oracle")
CASES = (
    ("strong", "Strong deficit", "under"),
    ("weak", "Weak deficit", "under"),
    ("boundary", "Boundary atom", "above"),
)
DEPTHS = (20, 50, 100, 200, 400, 800, 1600)


def _forest(ax, entries: Sequence[tuple[str, Estimate, str, str]], limits, minimum: float = 0.0):
    for j, (_, estimate, color, marker) in enumerate(entries):
        estimate.validate(minimum=minimum)
        ax.hlines(j, estimate.lower, estimate.upper, color=color)
        ax.plot(estimate.value, j, marker=marker, color=color, markerfacecolor="none", linestyle="none")
        ax.vlines([estimate.lower, estimate.upper], j-0.105, j+0.105, color=color, linewidth=0.6)
    ax.set_yticks(range(len(entries)), [entry[0] for entry in entries])
    ax.set_ylim(len(entries) - 0.5, -0.5)
    ax.set_xlim(limits)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x")


def render_anchor(
    marginal: Mapping[str, Estimate], paired: Mapping[str, Estimate], path: Path,
) -> None:
    """Show anchor marginal estimates (left) and prespecified paired estimates (right).

    `paired` is keyed by the Full-count variant, with both contrasts relative
    to the same directional result. The matched row is a sensitivity, not a
    second primary result. Point estimates and intervals are passed separately
    rather than deriving the paired interval from the marginal whiskers.
    """
    with display_context():
        fig, (ax, diff) = plt.subplots(1, 2, figsize=(FULL_WIDTH_IN, 1.65))
        fig.subplots_adjust(left=0.22, right=0.973, bottom=0.27, top=0.82, wspace=0.55)
        has_matched = MATCHED in paired or MATCHED in marginal
        methods = ANCHOR_METHODS if has_matched else ANCHOR_METHODS[:-1]
        entries = [(label, marginal[method], color, marker) for method in methods
                   for label, color, marker in [FIXED_STYLES[method]]]
        _forest(ax, entries, (-0.04, 1.04))
        ax.set(title="Under-call rate", xlabel="Audit replicates (%)", xticks=[0, 0.5, 1])
        ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0, symbol=""))
        contrasts = [("full_count", "Primary")]
        if has_matched:
            contrasts.append((MATCHED, "Matched error"))
        entries = [(label, paired[method], *FIXED_STYLES[method][1:]) for method, label in contrasts]
        _forest(diff, entries, (-1.10, 1.10), minimum=-1.0)
        diff.axvline(0, color="#777777", linestyle="--", linewidth=0.8, zorder=1)
        diff.set(title="Full-count minus directional", xlabel="Difference (percentage points)", xticks=[-1, -0.5, 0, 0.5, 1])
        diff.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0, symbol=""))
        save_vector(fig, path)
        plt.close(fig)


def _depth_axes(ax) -> None:
    ax.set_xscale("log")
    ax.set_xlim(17, 1900)
    ax.set_ylim(-0.05, 1.05)
    ax.xaxis.set_major_locator(FixedLocator([20, 100, 400, 1600]))
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.minorticks_off()
    ax.set_yticks([0, 0.5, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0, symbol=""))
    ax.grid(axis="y")


def render_depths(correct: Mapping[tuple[str, int, int, str], Estimate], path: Path) -> None:
    """Display Pr(correct directional conclusion) for two schedules.

    Keys are (case, repeat depth, item count, audit method). For the deficits
    the event is an under-call; for the included boundary atom it is an
    above-call. The full-count method is only measured at shallow depths.
    """
    with display_context():
        fig, axs = plt.subplots(2, 3, sharex=True, sharey=True, figsize=(FULL_WIDTH_IN, 3.40))
        fig.subplots_adjust(left=0.135, right=0.967, bottom=0.158, top=0.827, wspace=0.17, hspace=0.30)
        for i, (schedule, get_n) in enumerate([
            ("2,000 items", lambda m: 2000), ("640,000 labels", lambda m: 640000 // m),
        ]):
            for j, (case, title, call) in enumerate(CASES):
                ax = axs[i, j]
                if i == 0:
                    ax.set_title(f"{title}\n{call.capitalize()} calls")
                if j == 0:
                    ax.set_ylabel(schedule)
                _depth_axes(ax)
                for method in DEPTH_METHODS:
                    row = []
                    for m in DEPTHS:
                        key = (case, m, get_n(m), method)
                        if key not in correct and method == "full_count" and m > 100:
                            # A missing design cell is not zero; NaN also prevents a connecting line.
                            row.append(float("nan"))
                            continue
                        est = correct[key]
                        est.validate()
                        color = FIXED_STYLES[method][1]
                        ax.vlines(m, est.lower, est.upper, color=color, alpha=0.75)
                        row.append(est.value)
                    _, color, marker = FIXED_STYLES[method]
                    ax.plot(
                        DEPTHS, row, color=color, marker=marker,
                        markerfacecolor="none", linestyle="--" if method == "latent_oracle" else "-",
                    )
        keys = [Line2D([], [], color=color, marker=marker, markerfacecolor="white", label=label,
                       linestyle="--" if method == "latent_oracle" else "-")
                for method in DEPTH_METHODS for label, color, marker in [FIXED_STYLES[method]]]
        fig.legend(handles=keys, loc="upper center", ncol=len(keys), columnspacing=1.5)
        fig.supxlabel("Labels per audit item", y=0.015, fontsize=9)
        fig.supylabel("Audit replicates (%)", x=0.013, fontsize=9)
        save_vector(fig, path)
        plt.close(fig)


def render_budget(correct: Mapping[tuple[str, int, int, str], Estimate], path: Path) -> None:
    """Appendix: same Directional audit, including both budgets and the interior control."""
    schedules = (
        ("2,000 items", 0, "#005A8C", "o", "-"),
        ("640,000 labels", 640000, "#A84C00", "s", "--"),
        ("3,200,000 labels", 3200000, "#006648", "D", ":"),
    )
    with display_context():
        fig, axs = plt.subplots(2, 2, sharex=True, sharey=True, figsize=(FULL_WIDTH_IN, 3.55))
        fig.subplots_adjust(left=0.106, right=0.963, bottom=0.155, top=0.82, wspace=0.12, hspace=0.43)
        for ax, (case, title, call) in zip(axs.flat, (*CASES, ("interior", "Interior control", "above")), strict=True):
            _depth_axes(ax)
            ax.set_title(f"{title}: {call} calls")
            for label, budget, color, marker, linestyle in schedules:
                series = [correct[case, m, budget // m if budget else 2000, "directional"] for m in DEPTHS]
                for m, est in zip(DEPTHS, series, strict=True):
                    est.validate()
                    ax.vlines(m, est.lower, est.upper, color=color, alpha=0.75)
                ax.plot(DEPTHS, [x.value for x in series], color=color, marker=marker,
                        markerfacecolor="none", linestyle=linestyle, label=label)
        keys, labels = axs[0, 0].get_legend_handles_labels()
        fig.legend(keys, labels, loc="upper center", ncol=len(keys), columnspacing=1.5)
        fig.supxlabel("Labels per audit item", y=0.018, fontsize=9)
        fig.supylabel("Audit replicates (%)", x=0.013, fontsize=9)
        save_vector(fig, path)
        plt.close(fig)
