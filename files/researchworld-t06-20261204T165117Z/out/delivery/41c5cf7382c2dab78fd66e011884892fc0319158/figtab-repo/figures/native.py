"""Native winner and adjacent-order audit with distinct uniqueness evidence."""

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from stochastic import Audit, _AUDIT_STYLE
from style import FOCUS, GRID, INK, MUTED, TEXT_WIDTH_IN, LogicalBand, draw_band, paper_style, save_pdf
from table_text import percent, tex_text


@dataclass(frozen=True)
class AtBudget:
    k: int
    strict: Audit | None
    uniqueness: str
    exact_tie_attainable: bool

    @property
    def special(self):
        if self.strict == Audit.CERTIFIED:
            if self.exact_tie_attainable:
                return "†"
            if self.uniqueness != "strict_preserved":
                return "?"
        if self.strict == Audit.UNRESOLVED and self.uniqueness == "tie_or_overtake_witnessed":
            return "†" if self.exact_tie_attainable else "‡"
        return None


@dataclass(frozen=True)
class NativeDecision:
    name: str
    n: int
    band: LogicalBand | None  # endpoints in rows
    no_band_reason: str | None
    winner_drivers: tuple[str, ...]   # deduplicated textual lower/upper endpoint labels
    grid: tuple[AtBudget, AtBudget]  # registered targets 0.5%, 1%

    def __post_init__(self):
        if (self.band is None) == (self.no_band_reason is None):
            raise ValueError("give either logical bounds or their absence reason")
        if self.band and (self.band.lower is None or self.band.lower < 1 or
                          (self.band.upper is not None and self.band.upper > self.n)):
            raise ValueError("native strict radius endpoints must be feasible and positive")

    @property
    def abs_label(self):
        if self.no_band_reason:
            return self.no_band_reason
        lo, hi = self.band.lower, self.band.upper
        if hi is None:
            return f"≥{lo:,}"
        return f"{lo:,}" if self.band.exact else f"{lo:,}–{hi:,}"


@dataclass(frozen=True)
class NativeAuditPanel:
    name: str
    winner: NativeDecision
    adjacent: tuple[NativeDecision, ...]

    def __post_init__(self):
        if any(a.n != self.winner.n for a in self.adjacent):
            raise ValueError("native decisions must use the same schedule denominator")


def native_audit_pdf(panels: tuple[NativeAuditPanel, ...], output: Path):
    """Show all focal native decisions at 5.5 in; no clipping of known bounds."""
    if len(panels) != 3:
        raise ValueError("expected three native audit panels")
    rows = []
    for panel in panels:
        rows.append(("section", panel))
        rows.append(("winner", panel.winner))
        if panel.winner.winner_drivers:
            rows.extend(("drivers", line) for line in panel.winner.winner_drivers)
        rows.extend(("pair", row) for row in panel.adjacent)
        if panel is not panels[-1]:
            rows.append(("space", None))
    def h(kind, row):
        if kind in ("winner", "pair"):
            return 12.4 * max(1, len(row.name.splitlines()), len(row.abs_label.splitlines()))
        return {"section": 15., "drivers": 11.0, "space": 4.0}[kind]

    heights = [h(kind, row) for kind, row in rows]
    total = sum(heights)
    x_data = [100 * bound / row.n
              for kind, row in rows if kind in ("pair", "winner") and row.band is not None
              for bound in (row.band.lower, row.band.upper) if bound is not None]
    smallest = min(x_data, default=.5)
    largest = max(x_data, default=1.)
    # Keep the two priority percentages visible even if all radii are outside them.
    left = min(smallest, .5) / 1.35
    right = max(largest, 1.) * 1.35
    # At most a few log ticks; all point estimates/brackets in rows are additionally printed.
    candidates = [.001, .01, .1, 1., 10., 100.]
    ticks = [p for p in candidates if left < p < right]
    if len(ticks) < 2:
        ticks = [p for p in (.1, .5, 1., 2., 5.) if left < p < right]
    specials = {b.special for panel in panels for row in (panel.winner, *panel.adjacent)
                for b in row.grid if b.special}
    extra = 12. if specials else 0.
    height = total + 64. + extra
    bottom = (42. + extra) / height
    top = (42. + extra + total) / height
    with paper_style():
        fig = plt.figure(figsize=(TEXT_WIDTH_IN, height / 72))
        graph = fig.add_axes((.465, bottom, .224, top - bottom))
        graph.set_xscale("log")
        graph.set_xlim(left, right)
        graph.set_ylim(total, 0)
        graph.xaxis.set_major_locator(FixedLocator(ticks))
        graph.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
        graph.xaxis.set_minor_locator(NullLocator())
        graph.set_yticks([])
        graph.spines["left"].set_visible(False)
        graph.set_xlabel("Fitted rows (%; log)", labelpad=2)
        graph.tick_params(axis="x", pad=2, length=2)
        graph.grid(axis="x", color=GRID, linewidth=.65)
        graph.set_axisbelow(True)
        pos = .008
        x_rows = .71
        x_grid = (.879, .954)
        title_y = top + 8 / height
        for x, name, ha in ((pos, "Baseline decision", "left"), (x_rows, "Rows", "left"),
                            (x_grid[0], "0.5%", "center"), (x_grid[1], "1%", "center")):
            fig.text(x, title_y, name, ha=ha, va="center", fontweight="bold")
        done = 0.
        for (kind, row), rh in zip(rows, heights):
            y = done + rh / 2
            done += rh
            yf = top - y / height
            if kind == "space":
                continue
            if kind == "section":
                fig.text(pos, yf, f"{row.name}  •  {row.winner.n:,} fitted rows", va="center", fontweight="bold")
                for x, b in zip(x_grid, row.winner.grid):
                    fig.text(x, yf, f"{b.k:,}", ha="center", va="center", color=MUTED)
                graph.axhspan(done - rh, done, color="white", linewidth=0, zorder=2)
                graph.axhline(done, color=GRID, linewidth=.65, zorder=2)
                continue
            if kind == "drivers":
                fig.text(.019, yf, row, va="center", color=MUTED)
                continue
            if kind == "winner":
                graph.axhspan(done - rh, done, color=FOCUS, linewidth=0, zorder=0)
            fig.text(pos if kind == "winner" else .018, yf, row.name, va="center",
                     fontweight="bold" if kind == "winner" else "normal")
            fig.text(x_rows, yf, row.abs_label, va="center", color=MUTED if row.band is None else INK)
            if row.band is not None:
                lo = 100 * row.band.lower / row.n
                hi = None if row.band.upper is None else 100 * row.band.upper / row.n
                draw_band(graph, y, LogicalBand(lo, hi))
            for x, b in zip(x_grid, row.grid):
                if b.strict is None:
                    fig.text(x, yf, "—", ha="center", va="center", color=MUTED)
                else:
                    dot = Line2D([x], [yf], transform=fig.transFigure, ls="none", ms=4.8,
                                 **_AUDIT_STYLE[b.strict])
                    fig.add_artist(dot)
                if b.special:
                    fig.text(x + .013, yf, b.special, ha="left", va="center")
        kinds = [Line2D([], [], ls="none", ms=4.8, **_AUDIT_STYLE[q]) for q in Audit]
        fig.legend(kinds, [q.value for q in Audit], ncols=3, frameon=False,
                   loc="lower center", bbox_to_anchor=(.5, (.5 + extra) / height),
                   handlelength=1., borderpad=.18, columnspacing=1.15)
        if specials:
            labels = (('†', 'Exact tie attainable'), ('?', 'Uniqueness not certified'),
                      ('‡', 'Unique lead can end'))
            fig.text(.5, 6.8 / height,
                     '   '.join(f'{glyph} {text}' for glyph, text in labels if glyph in specials),
                     ha="center", va="center")
        try:
            save_pdf(fig, output)
        finally:
            plt.close(fig)


def native_priority_tex(panels: tuple[NativeAuditPanel, ...]) -> str:
    """Numeric rows/share companion for each Figure 1 decision."""
    lines = [r"\begin{tabular}{@{}llrr@{}}", r"\toprule",
             r"Decision & Strict radius (rows) & Lower (\%) & Upper (\%) \\", r"\midrule"]
    for i, panel in enumerate(panels):
        if i:
            lines.append(r"\addlinespace")
        lines.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{tex_text(panel.name)}}}}} \\")
        for row in (panel.winner, *panel.adjacent):
            label = tex_text(row.name)
            if row.band:
                lo = percent(row.band.lower / row.n)
                hi = percent(row.band.upper / row.n) if row.band.upper is not None else "--"
            else:
                lo = hi = "--"
            radius = tex_text(row.abs_label).replace("≥", r"$\ge$")
            lines.append(" & ".join([label, radius, lo, hi]) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return "\n".join(lines) + "\n"
