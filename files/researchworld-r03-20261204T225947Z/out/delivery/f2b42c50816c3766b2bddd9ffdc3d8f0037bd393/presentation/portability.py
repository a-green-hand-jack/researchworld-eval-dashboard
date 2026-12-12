"""Render controlled absolute error and the paired split interaction (F1)."""

from collections.abc import Sequence
from dataclasses import dataclass
import math
from pathlib import Path

from matplotlib.ticker import MaxNLocator

from .blocked_table import Estimate
from .style import CONTENT_FLOOR_TEX_PT, TEXTWIDTH_BP, figure_at_width, result_style, save_pdf, tex_pt_to_bp


# Pair line styles with markers; distinguish policies without depending on color.
_STYLES = (("#494949", "x", "--"), ("#00649C", "o", "-"),
           ("#8D451D", "s", "-."), ("#00695C", "^", ":"))


@dataclass(frozen=True)
class CommonCurve:
    label: str
    maes: Sequence[float | None]


def render_portability(
    ks: Sequence[int], curves: Sequence[CommonCurve], *, locked_k: int, matched_row_gain: Estimate,
    blocked_gain: Estimate, interaction: Estimate, output: Path
) -> None:
    """Use already-paired, analysis-owned estimates; no interval subtraction.

    The curves are on a single blocked common-target population. The row and
    blocked gains use random-minus-pooled and the same locked budget. The
    interaction is row gain minus blocked gain, not a separate method's error.
    """
    ks = list(ks)
    if not ks or ks[0] != 0 or ks != sorted(set(ks)) or any(k != int(k) for k in ks):
        raise ValueError("expected unique increasing integer attempted budgets, starting at zero")
    if locked_k not in ks or locked_k == 0:
        raise ValueError("locked contrast budget must be positive and represented in the curves")
    if not 1 <= len(curves) <= len(_STYLES) or len({c.label for c in curves}) != len(curves):
        raise ValueError("use one to four distinct curve labels; put extra series in the appendix")
    for curve in curves:
        if (not curve.label.strip() or len(curve.maes) != len(ks)
                or not any(m is not None for m in curve.maes)
                or any(m is not None and (not math.isfinite(m) or m < 0) for m in curve.maes)):
            raise ValueError(f"invalid absolute MAE curve: {curve.label!r}")

    with result_style(min_font_bp=tex_pt_to_bp(CONTENT_FLOOR_TEX_PT)):
        fig = figure_at_width(TEXTWIDTH_BP, 191)
        left, right = fig.subplots(ncols=2, width_ratios=(1.05, 1))

        for curve, (color, marker, line) in zip(curves, _STYLES):
            values = [math.nan if m is None else m for m in curve.maes]
            left.plot(ks, values, color=color, marker=marker, markersize=4,
                      linestyle=line, label=curve.label)
        left.set_title("Lineage-blocked fits", loc="left")
        left.axvline(locked_k, linewidth=0.65, color="#A6A6A6", linestyle=":", zorder=1)
        if len(ks) <= 8:
            left.set_xticks(ks)
        else:
            left.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
        left.set(xlabel="Attempted tasks (k)", ylabel="Family-macro MAE (points)")
        left.grid(axis="y")
        handles, labels = left.get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncols=len(curves),
                   handlelength=1.4, columnspacing=1.2)

        right.set_title(f"Paired gains, k = {locked_k}", loc="left")
        right.axvspan(-1, 1, alpha=0.15, color="#808080", linewidth=0, zorder=1)
        right.axvline(0, linewidth=0.8, color="#595959", linestyle="--", zorder=2)
        labels = ("Matched row gain", "Blocked gain", "Row − blocked gain")
        spread = [-1.0, 1.0]
        for y, e in enumerate((matched_row_gain, blocked_gain, interaction)):
            e.validate()
            if e.value is None:
                right.annotate("Not estimable", (0, y), ha="center", va="center", color="#595959")
                continue
            color = "#00649C" if y == 2 else "#242424"
            marker = "D" if y == 2 else "o"
            if e.low is not None:
                right.plot((e.low, e.high), (y, y), linestyle="-", color=color, linewidth=1.1,
                           marker="|", markersize=6, zorder=3)
                spread.extend((e.low, e.high))
            right.plot(e.value, y, linestyle="none", marker=marker, color=color,
                       markerfacecolor=color if e.low is not None else "white", markersize=4.2,
                       zorder=4)
            spread.append(e.value)
        margin = (max(spread) - min(spread)) * 0.10
        right.set(xlim=(min(spread) - margin, max(spread) + margin), ylim=(2.5, -0.5),
                  xlabel="MAE difference (points)", yticks=range(3), yticklabels=labels)
        right.tick_params(axis="y", length=0, pad=3)
        right.spines.left.set_visible(False)
        right.xaxis.set_major_locator(MaxNLocator(nbins=4))
        save_pdf(fig, output)
