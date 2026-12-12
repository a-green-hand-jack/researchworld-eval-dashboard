"""Draw one exact mean/median cap-history strip per matched entrant."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Sequence

from .breadth import Pair
from .ordering import History, OrderingBoard, classify
from .reachability import FigureSize, cap_text, plot_rc, plt
from matplotlib.patches import Patch


# Mean/median use the reachability figure's blue/orange hues; distinct
# lightness and opposing hatch angles also help in grayscale.
_STATE = {
    Pair.LEFT_FEWER: ("Mean needs fewer", "#164A6A", "#164A6A", None),
    Pair.RIGHT_FEWER: ("Median needs fewer", "#C56A1D", "#C56A1D", None),
    Pair.LEFT_ONLY: ("Only mean reachable", "#C4E3F1", "#164A6A", "//"),
    Pair.RIGHT_ONLY: ("Only median reachable", "#F8D6C0", "#9A3700", "\\\\"),
    Pair.FINITE_TIE: ("Finite tie", "#C8C8C8", "#666666", None),
    Pair.NEITHER: ("Neither reachable", "#F5F5F5", "#AAAAAA", None),
    Pair.UNRESOLVED: ("Unresolved relation", "#EFE3F5", "#654A77", "xx"),
}


def _reversal_counts(board: OrderingBoard, end: Fraction) -> str:
    label = f"0–{cap_text(end)}"
    counts = board.counts_through(end)
    joint = counts[History.FINITE_REVERSAL]
    one_sided = counts[History.ONE_SIDED_REVERSAL]
    unknown = counts[History.UNRESOLVED]
    return f"{label}: {joint} both finite, {one_sided} one-sided" + (f", {unknown} unclear" if unknown else "")


def _row_sort(rows):
    categories = {kind: idx for idx, kind in enumerate(History)}
    return sorted(rows, key=lambda e: (
        categories[classify(rows[e])],
        next((x.lo for x in rows[e] if x.state != Pair.NEITHER), float("inf")),
        e,
    ))


def _merge_relations(bands):
    # Analysis partitions by budgets *and* relation. For the strip encoding,
    # merge neighboring intervals with the same relation so PDF viewers do not
    # draw seams that appear to be spurious cap transitions.
    out = []
    for band in bands:
        if out and out[-1].state == band.state:
            out[-1] = replace(out[-1], hi=band.hi, right_closed=band.right_closed)
        else:
            out.append(band)
    return out


def render_ordering(
    boards: Sequence[OrderingBoard], shown_end: Fraction, size: FigureSize, output: Path,
    *, main_end: Fraction = Fraction(20),
) -> dict[str, list[str]]:
    """Return entrant IDs top-to-bottom for the reproducible source map."""
    if not 1 <= len(boards) <= 2 or len({b.name for b in boards}) != len(boards):
        raise ValueError("Plot one or two boards with unique labels")
    if output.suffix != ".pdf" or shown_end <= 0:
        raise ValueError("Provide a vector PDF path and a positive cap window")
    histories = [(b, b.rows_through(shown_end)) for b in boards]
    present = {band.state for _, rows in histories for seq in rows.values() for band in seq}
    legend_states = list(_STATE) if Pair.UNRESOLVED in present else list(_STATE)[:-1]
    n_legend = len(legend_states)
    rowmap = {}
    with plt.rc_context({**plot_rc(size), "hatch.linewidth": 0.4}):
        h = max(3.0, min(4.6, 1.65 + 0.032 * max(len(b.cohort) for b in boards)))
        fig = plt.figure(figsize=(size.width_in, h), layout="constrained")
        try:
            gs = fig.add_gridspec(2, len(boards), height_ratios=[0.40, 1])
            legend = fig.add_subplot(gs[0, :])
            legend.set_axis_off()
            legend.legend([
                Patch(facecolor=_STATE[state][1], edgecolor=_STATE[state][2],
                      label=_STATE[state][0], hatch=_STATE[state][3], linewidth=0.4)
                for state in legend_states
            ], [_STATE[s][0] for s in legend_states], loc="lower center",
                ncols=3 if n_legend == 6 else 2, frameon=False,
                columnspacing=1.25, handletextpad=0.5, title="Mean–median breadth by cap (panel counts are reversals)",
                title_fontsize=size.font_pdf_pt)
            for j, (board, rows) in enumerate(histories):
                ax = fig.add_subplot(gs[1, j])
                order = _row_sort(board.rows_through(main_end))
                rowmap[board.name] = order
                height = 0.84 if len(order) <= 60 else 1.0
                for i, e in enumerate(order):
                    for band in _merge_relations(rows[e]):
                        _, face, edge, hatch = _STATE[band.state]
                        a, b = band.lo, band.hi
                        singleton = a == b
                        if board.domain.step is not None:
                            # Extend to midpoints of lattice cells. This is a
                            # display convention; no off-lattice results exist.
                            a -= board.domain.step / 2
                            b += board.domain.step / 2
                        if a < b:
                            ax.broken_barh([(float(a), float(b - a))], (i, height),
                                           facecolor=face, edgecolor=edge if hatch else "none",
                                           hatch=hatch, linewidth=0)
                        if singleton:
                            ax.plot(float(band.lo), i + height / 2, marker="|", linestyle="none",
                                    ms=2.6, markeredgewidth=0.65, color=edge, clip_on=False, zorder=4)
                title = f"{board.name} ($n={len(order)}$)"
                windows = tuple(dict.fromkeys((main_end, board.domain.end)))
                for end in windows:
                    title += "\n" + _reversal_counts(board, end)
                ax.set_title(title)
                ax.set_xlim(0, float(shown_end))
                ax.set_ylim(len(order), 0)
                ax.set_xticks([float(shown_end * Fraction(i, 4)) for i in range(5)])
                ax.set_yticks([])
                ax.spines["left"].set_visible(False)
                ax.tick_params(length=2.4, pad=2.3)
            fig.supxlabel("Additive cap (points per task)", fontsize=size.font_pdf_pt)
            fig.supylabel("Matched entrants (one row each)", fontsize=size.font_pdf_pt)
            output.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(output, metadata={"CreationDate": None, "ModDate": None})
        finally:
            plt.close(fig)
    return rowmap
