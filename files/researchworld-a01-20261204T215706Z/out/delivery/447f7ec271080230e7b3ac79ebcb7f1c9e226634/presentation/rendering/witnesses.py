"""Case traces from verified inverse-frontier intervals (not sampled caps)."""

from __future__ import annotations

from matplotlib.ticker import FixedLocator

from panels import STROKES
from study import Board
from vector import tex_font_size

# Analysis packet FINDINGS.md names these two same-entrant witnesses to
# contrast a finite-breadth reversal and one needing an unreachable rule.
EXAMPLES = {
    "helm": (58, "mean_fewer", "median_fewer"),
    "open": (4012, "mean_only", "median_fewer"),
}


def plot_witness(ax, board: Board, min_font_bp: float) -> None:
    p, *selected = EXAMPLES[board.key]
    doc = board.frontiers[p]
    limit = 20
    m = board.m
    unavailable = m * 1.155
    ax.axhline(unavailable, linewidth=0.55, color="#bcbcbc", zorder=0)
    last = None
    for start, stop, _, km, kd in doc["intervals"]:
        lo = float(board.cap_at(start))
        hi = min(limit, float(board.cap_at(stop)))
        if hi <= lo:
            continue
        for i, rule in enumerate(("mean", "median")):
            color, dashes, marker, lw = STROKES[rule]
            k = (km, kd)[i]
            y = unavailable if k is None else k
            ax.hlines(y, lo, hi, colors=color, linewidths=lw,
                      linestyles=dashes, zorder=3)
            if last is not None and last[i] != k:
                before = last[i]
                if before is not None and k is not None:
                    ax.vlines(lo, k, before, colors=color, linewidths=0.70,
                              linestyles=dashes, zorder=2)
                # Do not draw numeric transitions from the separate infinity band.
                elif k is not None:
                    ax.plot(lo, k, marker=marker, color=color, markerfacecolor="white",
                            markersize=3.4, markeredgewidth=0.75, zorder=5)
        last = km, kd
    for tag in selected:
        w = doc["main"][tag]
        x = float(board.cap_at(w["cap"]))
        ax.axvline(x, linewidth=0.55, color="#555555", linestyle=(0, (2, 2)), zorder=1)
        for rule in ("mean", "median"):
            color, _, marker, _ = STROKES[rule]
            k = w[rule]["k"]
            ax.plot(x, k if k is not None else unavailable, marker=marker, markersize=4.4,
                    color=color, markeredgecolor="white", markeredgewidth=0.7, zorder=6)
    ax.set_xlim(-0.3, 20.3)
    ax.set_ylim(-m * 0.05, 1.22 * m)
    ax.xaxis.set_major_locator(FixedLocator([0, 5, 10, 15, 20]))
    ticks = [0, 15, 30, 45, m] if board.key == "helm" else [0, 2, 4, m]
    ax.set_yticks([*ticks, unavailable], [*[str(k) for k in ticks], "Unreachable"])
    ax.grid(axis="y", color="#d2d2d2", linewidth=0.55)
    name = "HELM" if board.key == "helm" else "Open LLM"
    ax.set_title(f"Selected {name} entrant", loc="left",
                 fontsize=tex_font_size(min_font_bp + 1), fontweight="bold")
    ax.set_xlabel("Score cap (points)", fontsize=tex_font_size(min_font_bp + 1))
    ax.set_ylabel("Minimum tasks", fontsize=tex_font_size(min_font_bp + 1))
