"""C2: fidelity and severity across prespecified exact-gap strata."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby
from math import ceil
from pathlib import Path
from typing import Sequence

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .style import BLUE, GRID, MUTED, ORANGE, Estimate, horizontal_measure, rc, write_pdf


@dataclass(frozen=True)
class GapRow:
    cell: str
    stratum: str
    cases: int
    valid: int
    wrong: int
    mismatch: Estimate
    wrong_regret: Estimate
    wrong_cases: int

    def __post_init__(self) -> None:
        if not self.cell or not self.stratum:
            raise ValueError("condition and relative-gap labels are required")
        if self.cases < 0 or not 0 <= self.wrong <= self.valid or (self.cases == 0 and self.valid != 0):
            raise ValueError("invalid stratum support")
        self.mismatch.validate_range(0, 1, "wrong among valid fits")
        self.wrong_regret.validate_range(0, 2, "normalized signed regret among wrong fits")
        if bool(self.valid) != (self.mismatch.value is not None):
            raise ValueError("wrong among valid requires valid displays")
        if bool(self.wrong) != (self.wrong_regret.value is not None):
            raise ValueError("severity among wrong displays requires wrong displays")
        if not 0 <= self.wrong_cases <= min(self.wrong, self.cases) or bool(self.wrong_cases) != bool(self.wrong):
            raise ValueError("invalid distinct-case support for regret")
        if self.wrong_cases == 1 and self.wrong_regret.low is not None:
            raise ValueError("one-case regret must not carry an interval")


def _upper(estimates: Sequence[Estimate], maximum: float) -> float:
    highest = max((100 * v for measure in estimates for v in measure.values()), default=0)
    if highest == 0:
        return 1.0
    # Use a domain starting at zero, with a tick range suitable for even small regrets.
    return next((lim for lim in (0.1, 0.25, 0.5, 1, 2, 5) if highest <= lim),
                min(maximum, 5.0 * ceil(highest / 5)))


def _panel(fig: Figure, left: float, right: float, bottom: float, top: float,
           body: float, maximum: float, xlabel: str):
    ax = fig.add_axes([left, bottom, right - left, top - bottom])
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis="x", pad=1.8)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID, lw=0.6)
    loc = MaxNLocator(nbins=3, steps=[1, 2, 2.5, 5, 10])
    ax.set_xticks([val for val in loc.tick_values(0, maximum) if 0 <= val <= maximum])
    ax.set(xlim=(-0.04 * maximum, 1.04 * maximum), ylim=(body, -0.30))
    ax.set_xlabel(xlabel, labelpad=2.5)
    return ax


def render_boundary(rows: Sequence[GapRow], output: Path, *, width_in: float = 5.5,
                    regret_label: str = "Normalized regret (%)") -> None:
    """Draw each model/score separately, with readable gaps and support.

    Provide the same ordered oracle-gap strata for each condition, including
    empty strata. The values already carry analysis-owned uncertainty.
    """
    if not rows or len({(row.cell, row.stratum) for row in rows}) != len(rows):
        raise ValueError("expect nonempty, unique model/score × stratum rows")
    groups = [(cell, list(group)) for cell, group in groupby(rows, key=lambda r: r.cell)]
    strata = tuple(row.stratum for row in groups[0][1])
    if (len({cell for cell, _ in groups}) != len(groups) or
            any(tuple(row.stratum for row in group) != strata for _, group in groups)):
        raise ValueError("condition rows must be contiguous and use the same ordered strata")

    with rc():
        row_height = 0.17
        body_rows = len(rows) + 1.10 * len(groups) + 0.4
        body_in = row_height * body_rows
        height = body_in + 0.94
        fig = Figure(figsize=(width_in, height))
        bottom, top = 0.54 / height, (0.54 + body_in) / height
        mismatch = _panel(fig, 0.165, 0.408, bottom, top, body_rows - 0.3,
                          _upper([row.mismatch for row in rows], 100), "Wrong among valid (%)")
        regret = _panel(fig, 0.455, 0.702, bottom, top, body_rows - 0.3,
                        _upper([row.wrong_regret for row in rows], 200), regret_label)
        headings = fig.add_axes([0.008, bottom, 0.46, top - bottom], frameon=False)
        ledger = fig.add_axes([0.724, bottom, 0.268, top - bottom], frameon=False)
        for ax in (headings, ledger):
            ax.set(xlim=(0, 1), ylim=(body_rows - 0.3, -0.3), xticks=[], yticks=[])
        headings.set_zorder(8)
        title_y = top + 0.20 / height
        fig.text(0.012, title_y, "Gap (%)", fontweight="bold", va="center")
        fig.text(0.165, title_y, "a   Mismatch", fontweight="bold", va="center")
        fig.text(0.455, title_y, "b   Severity if wrong", fontweight="bold", va="center")
        ledger.text(0.18, 1 + 0.20 / body_in, "Cases", va="center", ha="center", transform=ledger.transAxes)
        ledger.text(0.71, 1 + 0.20 / body_in, "Wrong / valid", va="center", ha="center", transform=ledger.transAxes)

        y = 0.2
        for cell, group in groups:
            ledger.hlines(y - 0.35, 0.0, 1.0, color=GRID, lw=0.5)
            headings.text(0.0, y, cell, fontweight="bold", va="center",
                          bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.4})
            for row in group:
                y += 1
                headings.text(0.02, y, row.stratum, va="center")
                horizontal_measure(mismatch, row.mismatch, y, color=BLUE, marker="o", open_marker=True)
                horizontal_measure(regret, row.wrong_regret, y, color=ORANGE, marker="D",
                                   open_marker=row.wrong_cases == 1)
                for ax, metric in ((mismatch, row.mismatch), (regret, row.wrong_regret)):
                    if metric.value is None:
                        ax.text(0.97, y, "NA", ha="right", va="center", color=MUTED,
                                transform=ax.get_yaxis_transform())
                ledger.text(0.18, y, f"{row.cases:,d}", ha="center", va="center")
                ledger.text(0.71, y, f"{row.wrong:,d} / {row.valid:,d}", ha="center", va="center")
            y += 1.10
        write_pdf(fig, output)
