"""Vector figure renderers. Inputs are presentation views of locked analysis outputs.

No statistical aggregation, interval construction or imputation belongs here.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator


PRIMARY = (
    ("score_rmse", "Score RMSE"),
    ("near_order_error", "Near-tie order error"),
)
RISK = (
    ("score", "Full scores"),
    ("near_gap", "Near-tie gaps"),
)
MARKERS = ("o", "s", "^", "v", "D", "P", "X")
INK = "#242424"
BLUE = "#075985"
GREY = "#696969"
BAND = "#eef1f2"


def _number(value: Any, field: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{field}: expected a finite number, got {value!r}")
    return float(value)


def _interval(values: Any, field: str) -> tuple[float, float]:
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError(f"{field}: expected two interval endpoints")
    lo, hi = (_number(v, field) for v in values)
    if lo > hi:
        raise ValueError(f"{field}: endpoints not in order")
    return lo, hi


def _labels(data: dict) -> list[str]:
    labels = data["benchmarks"]
    if (
        not isinstance(labels, list)
        or not all(isinstance(x, str) and x.strip() for x in labels)
        or not 1 <= len(labels) <= len(MARKERS)
        or len(set(labels)) != len(labels)
    ):
        raise ValueError("expected a list of unique nonempty benchmark labels")
    return labels


def _panel_values(panel: dict, labels: list[str]) -> dict:
    values = panel["benchmarks"]
    if set(values) != set(labels):
        raise ValueError("each panel needs exactly the listed benchmarks (use null if undefined)")
    return values


def _style(min_pt: float) -> dict:
    return {
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica"],
        # The official kit calls for Type 1 fonts; use TeX's PSNFSS Helvetica.
        "text.usetex": True,
        "text.latex.preamble": r"\usepackage[T1]{fontenc}\usepackage{textcomp}",
        "font.size": min_pt + .5,
        "axes.titlesize": min_pt + 1,
        "axes.labelsize": min_pt + .5,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.edgecolor": GREY,
        "axes.linewidth": .65,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "axes.unicode_minus": False,
        "pdf.fonttype": 42,  # fallback for non-TeX glyphs; QA checks embedded Type 1
    }


def _contrast(ax: plt.Axes, title: str, panel: dict, labels: list[str]) -> None:
    margin = _number(panel["margin_pp"], "margin_pp")
    if margin <= 0:
        raise ValueError("the practical margin must be positive")
    values = _panel_values(panel, labels)
    n = len(labels)
    macro_y = n + .42
    lo, hi = -margin, margin
    any_defined = False
    ax.axvspan(-margin, margin, color=BAND, zorder=0)
    ax.axvline(0, color=GREY, linewidth=.9, zorder=1)
    ax.axhline(n - .38, color="#c4c4c4", linewidth=.7, zorder=1)
    for i, label in enumerate(labels):
        point = values[label]
        if point is None:
            ax.text(.98, i, "n/a", ha="right", va="center", transform=ax.get_yaxis_transform())
        else:
            x = _number(point, label)
            any_defined = True
            lo, hi = min(lo, x), max(hi, x)
            ax.plot(x, i, "o", color=INK, ms=4.3, zorder=3)
    macro = panel["macro"]
    if macro is None:
        if any_defined:
            raise ValueError(f"{title}: defined benchmarks but missing macro")
        ax.text(.98, macro_y, "n/a", ha="right", va="center", transform=ax.get_yaxis_transform())
    else:
        if not any_defined:
            raise ValueError(f"{title}: macro supplied without any defined benchmarks")
        x = _number(macro["estimate_pp"], "macro estimate")
        group = _interval(macro["group_interval_pp"], "group interval")
        expanded_values = macro["mc_expanded_interval_pp"]
        expanded = (
            None if expanded_values is None else _interval(expanded_values, "MC expansion")
        )
        if expanded is not None:
            if expanded[0] > group[0] or expanded[1] < group[1]:
                raise ValueError("the MC-expanded interval must contain the group interval")
            ax.hlines(macro_y, *expanded, color=BLUE, linewidth=.9, zorder=2)
            ax.vlines(expanded, macro_y - .102, macro_y + .102, color=BLUE, linewidth=.9, zorder=2)
        bounds = (*group, *(expanded or ()), x)
        lo, hi = min(lo, *bounds), max(hi, *bounds)
        ax.hlines(macro_y, *group, color=BLUE, linewidth=3, zorder=3)
        ax.plot(x, macro_y, "D", ms=5.8, markerfacecolor=BLUE, markeredgecolor="white", zorder=4)
    pad = .08 * (hi - lo)
    ax.set(
        xlim=(lo - pad, hi + pad), ylim=(n + .95, -.6),
        yticks=[*range(n), macro_y],
        yticklabels=[*labels, "Equal-weight mean"], title=title,
    )
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", length=3, width=.65)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))


def primary_figure(data: dict, output: Path, *, width_in: float, min_pt: float) -> None:
    """Show the cross-benchmark contrasts and macro interval, with different endpoint scales."""
    labels = _labels(data)
    with mpl.rc_context(_style(min_pt)):
        height_in = (len(labels) + 3.4) * (min_pt + 6.5) / 72
        fig, axes = plt.subplots(1, 2, sharey=True, figsize=(width_in, height_in), layout="constrained")
        try:
            for ax, (key, title) in zip(axes, PRIMARY, strict=True):
                _contrast(ax, title, data[key], labels)
            axes[0].get_yticklabels()[-1].set_weight("bold")
            axes[1].tick_params(labelleft=False)
            fig.supxlabel(r"Audit \textminus{} full-budget gp-IRT (percentage points)")
            _save(fig, output)
        finally:
            plt.close(fig)


def _risk(ax: plt.Axes, title: str, panel: dict, labels: list[str]) -> str:
    values = _panel_values(panel, labels)
    coordinates = []
    for label, marker in zip(labels, MARKERS):
        cell = values[label]
        if cell is None:
            continue
        x, y, tuned = tuple(_number(cell[key], f"{label}/{key}") for key in (
            "core_squared_error_pp2", "unit_power_variance_pp2", "tuned_power_variance_pp2",
        ))
        if min(x, y, tuned) < 0:
            raise ValueError("squared errors and variances must be nonnegative")
        coordinates.extend([x, y, tuned])
        ax.plot((x, x), (y, tuned), color=GREY, linewidth=.85, zorder=2)
        ax.plot(x, tuned, marker, color=BLUE, ms=6.2, zorder=3)
        # Plot the hollow marker last: a ring on a solid marker means they coincide.
        ax.plot(x, y, marker, markerfacecolor="none", markeredgecolor=INK, ms=8, zorder=4)
    return _risk_axes(ax, title, coordinates)


def _risk_axes(ax: plt.Axes, title: str, coordinates: list[float]) -> str:
    ax.set_title(title)
    if not coordinates:
        ax.text(.5, .5, "No defined cases", transform=ax.transAxes, ha="center", va="center")
        ax.set_xticks([])
        ax.set_yticks([])
        return "undefined"
    mn, mx = min(coordinates), max(coordinates)
    if mn > 0 and mx / mn >= 12:
        ax.set(xscale="log", yscale="log")
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_locator(LogLocator(base=10, numticks=5))
            axis.set_major_formatter(FuncFormatter(lambda value, _pos: f"{value:g}"))
        bounds = mn / 1.4, mx * 1.4
        scale = "log"
    else:
        pad = .10 * mx if mx > 0 else .1
        bounds = -pad / 2, mx + pad
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_locator(MaxNLocator(nbins=4, prune="lower"))
        scale = "linear"
    ax.plot(bounds, bounds, linestyle="--", linewidth=.9, color=GREY, zorder=1)
    ax.set(xlim=bounds, ylim=bounds, aspect="equal")
    ax.tick_params(axis="both", length=3, width=.65)
    return scale


def risk_figure(data: dict, output: Path, *, width_in: float, min_pt: float) -> dict[str, str]:
    """Plot matched same-core risks; never compare against a full-budget baseline here."""
    labels = _labels(data)
    with mpl.rc_context(_style(min_pt)):
        height_in = .52 * width_in + .3
        fig = plt.figure(figsize=(width_in, height_in), layout="constrained")
        try:
            # Reserve a layout row for the legend; it must not obscure the plot.
            gs = fig.add_gridspec(2, 2, height_ratios=[4.7, 1])
            axes = [fig.add_subplot(gs[0, j]) for j in range(2)]
            legend = fig.add_subplot(gs[1, :])
            legend.axis("off")
            scales = {}
            for ax, (key, title) in zip(axes, RISK, strict=True):
                scales[key] = _risk(ax, title, data[key], labels)
                ax.set_xlabel(r"Core-only squared error (pp\texttwosuperior{})")
            fig.supylabel(r"Exact audit variance (pp\texttwosuperior{})")
            handles = [
                Line2D([], [], color=INK, marker=marker, linestyle="none", label=label, ms=6)
                for label, marker in zip(labels, MARKERS)
            ]
            legend.legend(handles=handles, ncol=min(4, len(handles)), loc="center", frameon=False,
                          columnspacing=1.1, handlelength=1.0, handletextpad=.35)
            _save(fig, output)
            return scales
        finally:
            plt.close(fig)


def _save(fig: plt.Figure, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    # Preserve the designed physical page width; LaTeX places the finished PDF.
    fig.savefig(output, format="pdf", metadata={"CreationDate": None})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["primary", "same-core"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width-in", type=float, required=True, help="actual LaTeX placement width in inches")
    parser.add_argument("--min-pt", type=float, required=True, help="venue minimum figure type in PDF points")
    args = parser.parse_args()
    for field in ("width_in", "min_pt"):
        value = getattr(args, field)
        if not math.isfinite(value) or value <= 0:
            parser.error(f"--{field.replace('_', '-')} must be positive and finite")
    if args.output.suffix != ".pdf":
        parser.error("output path must end in .pdf")
    if args.output.resolve() == args.input.resolve():
        parser.error("input and output must be different files")
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if args.kind == "primary":
        primary_figure(data, args.output, width_in=args.width_in, min_pt=args.min_pt)
    else:
        scales = risk_figure(data, args.output, width_in=args.width_in, min_pt=args.min_pt)
        print(json.dumps(scales, sort_keys=True))


if __name__ == "__main__":
    main()
