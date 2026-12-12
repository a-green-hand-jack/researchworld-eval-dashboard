"""C1: compare signed-list error with and without full-cap repeat agreement.

`AuditRow` is the display interface, not an analysis or source-file schema.
Rate estimates and paired intervals must be supplied by the experiment owner.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby
from math import ceil
from pathlib import Path
from typing import Sequence

from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from .style import BLUE, GRID, INK, MUTED, ORANGE, Estimate, horizontal_measure, rc, write_pdf


@dataclass(frozen=True)
class AuditRow:
    cell: str
    estimator: str
    wrong_valid: Estimate
    wrong_among_agreeing: Estimate
    paired_delta: Estimate
    attempts: int
    pairs: int
    unavailable: int
    agreements: int
    wrong_agreements: int

    def __post_init__(self) -> None:
        if not self.cell or not self.estimator:
            raise ValueError("cell and estimator labels are required")
        if self.attempts <= 0 or self.pairs <= 0:
            raise ValueError("the audit display requires observed attempts and eligible repeat pairs")
        if not 0 <= self.unavailable <= self.attempts:
            raise ValueError("unavailable attempts out of range")
        if not 0 <= self.wrong_agreements <= self.agreements <= self.pairs:
            raise ValueError("agreement counts out of range")
        self.wrong_valid.validate_range(0, 1, "wrong among valid single runs")
        self.wrong_among_agreeing.validate_range(0, 1, "wrong among agreeing pairs")
        self.paired_delta.validate_range(-1, 1, "paired difference in rates")
        if (self.agreements == 0) != (self.wrong_among_agreeing.value is None):
            raise ValueError("wrong among agreements is defined only with observed agreements")
        if (self.unavailable == self.attempts) != (self.wrong_valid.value is None):
            raise ValueError("single-run wrong among valid is defined only with valid runs")
        if self.wrong_valid.value is None or self.wrong_among_agreeing.value is None:
            if self.paired_delta.value is not None:
                raise ValueError("no paired difference when a component rate is undefined")
        else:
            implied = self.wrong_among_agreeing.value - self.wrong_valid.value
            if self.paired_delta.value is None or abs(implied - self.paired_delta.value) > 1e-8:
                raise ValueError("paired difference point must be agreement minus single-run mismatch")


def _axis(fig: Figure, x0: float, x1: float, bottom: float, top: float):
    ax = fig.add_axes([x0, bottom, x1 - x0, top - bottom])
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis="x", pad=1.8)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    return ax


def _ticks(ax, minimum: float, maximum: float, *, bins: int) -> None:
    ticks = MaxNLocator(nbins=bins, steps=[1, 2, 2.5, 5, 10]).tick_values(minimum, maximum)
    ax.set_xticks([value for value in ticks if minimum <= value <= maximum])
    pad = 0.04 * (maximum - minimum)
    ax.set_xlim(minimum - pad, maximum + pad)


def render_audit(rows: Sequence[AuditRow], output: Path, *, width_in: float = 5.5) -> None:
    """Render ordered, contiguous cell groups; rates in fractions, supports counts."""
    if not rows or len({(r.cell, r.estimator) for r in rows}) != len(rows):
        raise ValueError("provide nonempty, unique audit conditions")
    groups = [(cell, list(group)) for cell, group in groupby(rows, key=lambda r: r.cell)]
    if len({cell for cell, _ in groups}) != len(groups):
        raise ValueError("each cell must occupy one contiguous group")

    with rc():
        # The native canvas equals the intended print width. Each condition
        # occupies 0.18 in; group headings align across both panels.
        row_step = 0.18
        body_in = row_step * (len(rows) + 1.15 * len(groups) + 0.3)
        height = body_in + 1.06
        fig = Figure(figsize=(width_in, height))
        bottom, top = 0.63 / height, (0.63 + body_in) / height
        rate = _axis(fig, 0.182, 0.423, bottom, top)
        delta = _axis(fig, 0.474, 0.670, bottom, top)
        ledger = fig.add_axes([0.685, bottom, 0.312, top - bottom], frameon=False)
        ledger.set(xticks=[], yticks=[], xlim=(0, 1))
        labels = fig.add_axes([0.008, bottom, 0.32, top - bottom], frameon=False)
        labels.set(xticks=[], yticks=[], xlim=(0, 1))
        # The label panel may extend over the plotting panel only on group
        # header rows, where there are no measurements.
        labels.set_zorder(8)
        for ax in (labels, rate, delta, ledger):
            ax.set_ylim(body_in / row_step - 0.3, -0.3)

        rates = [100 * v for r in rows for e in (r.wrong_valid, r.wrong_among_agreeing) for v in e.values()]
        diffs = [100 * abs(v) for r in rows for v in r.paired_delta.values()]
        rate_upper = min(100.0, max(5.0, 5.0 * ceil(max(rates, default=0.0) / 5.0)))
        diff_upper = min(100.0, max(2.0, 2.0 * ceil(max(diffs, default=0.0) / 2.0)))
        _ticks(rate, 0, rate_upper, bins=4)
        _ticks(delta, -diff_upper, diff_upper, bins=2)
        delta.axvline(0, color=MUTED, lw=0.9, zorder=1)
        rate.set_xlabel("Wrong display (%)", labelpad=2.5)
        delta.set_xlabel("Difference (pp)", labelpad=2.5)
        header_y = top + 0.19 / height
        fig.text(0.182, header_y, "a   Wrong signed set", fontweight="bold", va="center")
        fig.text(0.474, header_y, "b   Difference", fontweight="bold", va="center")
        for x, title in ((0.16, "Same\nset"), (0.49, "Same\nwrong set"), (0.84, "No\ndisplay")):
            ledger.text(x, 1 + 0.18 / body_in, title, va="center", ha="center", transform=ledger.transAxes)

        y = 0.2
        for cell, group in groups:
            # Thin row separator only in the count area; do not cross labels.
            ledger.hlines(y - 0.35, 0.0, 1.0, color=GRID, lw=0.5)
            labels.text(0.0, y, cell, fontweight="bold", ha="left", va="center",
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.4})
            for row in group:
                y += 1.0
                labels.text(0.030, y, row.estimator, ha="left", va="center")
                horizontal_measure(rate, row.wrong_valid, y - 0.19, color=BLUE, marker="o", open_marker=True)
                horizontal_measure(rate, row.wrong_among_agreeing, y + 0.19, color=ORANGE, marker="D")
                horizontal_measure(delta, row.paired_delta, y, color=INK, marker="s")
                if row.wrong_valid.value is None or row.wrong_among_agreeing.value is None:
                    if row.wrong_valid.value is None and row.wrong_among_agreeing.value is None:
                        missing_y, missing_text = y, "Both NA"
                    else:
                        missing_y = y - 0.19 if row.wrong_valid.value is None else y + 0.19
                        missing_text = "NA"
                    rate.text(0.97, missing_y, missing_text, color=MUTED, transform=rate.get_yaxis_transform(),
                              ha="right", va="center")
                if row.paired_delta.value is None:
                    delta.text(0.97, y, "NA", color=MUTED, transform=delta.get_yaxis_transform(),
                               ha="right", va="center")
                unavailable_pct = row.unavailable / row.attempts * 100
                unavailable = ("<0.01%" if 0 < unavailable_pct < 0.01 else
                               f"{unavailable_pct:.2f}".rstrip("0").rstrip(".") + "%")
                for x, value in ((0.16, f"{row.agreements:,d}"), (0.49, f"{row.wrong_agreements:,d}"),
                                 (0.84, unavailable)):
                    ledger.text(x, y, value, ha="center", va="center")
            y += 1.15

        handles = [
            Line2D([], [], marker="o", color=BLUE, markerfacecolor="white", lw=0.9, markersize=3.6,
                   label="Among valid single runs"),
            Line2D([], [], marker="D", color=ORANGE, lw=0.9, markersize=3.6,
                   label="Among agreeing pairs"),
        ]
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.50, 0.005),
                   frameon=False, ncols=2, handlelength=1.6, columnspacing=1.2, borderpad=0.15)
        write_pdf(fig, output)
