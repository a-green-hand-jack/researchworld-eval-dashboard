"""Render reachability and paired counts without re-solving any cases."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import Mapping, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from .breadth import Panel, Pair, RULES


TEX_PT_PER_IN = 72.27


@dataclass(frozen=True)
class BoardPanel:
    name: str
    cases: Panel


@dataclass(frozen=True)
class FigureSize:
    # Physical width intended for \includegraphics. Matplotlib uses big points
    # (1/72 in), not TeX points (1/72.27 in).
    width_tex_pt: float
    min_font_tex_pt: float

    @property
    def width_in(self):
        if not 0 < self.width_tex_pt < 2000:
            raise ValueError("Specify an actual placed width in TeX points")
        return self.width_tex_pt / TEX_PT_PER_IN

    @property
    def font_pdf_pt(self):
        if not 0 < self.min_font_tex_pt < 30:
            raise ValueError("Specify the minimum type size in TeX points")
        # A small allowance for rounding/clipping audits and export handling.
        return max(8.5, self.min_font_tex_pt * 72 / TEX_PT_PER_IN + 0.35)


_RULE_STYLE = {
    "mean": dict(color="#16648F", linestyle="-", linewidth=1.9),
    "median": dict(color="#AB4100", linestyle=(0, (4, 2)), linewidth=1.5),
    "borda": dict(color="#136C4F", linestyle=(0, (1, 2)), linewidth=1.6),
}


def cap_text(cap: Fraction) -> str:
    return str(cap.numerator) if cap.denominator == 1 else format(float(cap), ".6g")


def _ticks(m: int) -> list[int]:
    if m <= 4:
        return list(range(m + 1))
    return [0, round(m / 3), round(2 * m / 3), m]


def plot_rc(size: FigureSize) -> dict:
    return {
        "font.family": "DejaVu Sans",
        "font.size": size.font_pdf_pt,
        "axes.titlesize": size.font_pdf_pt,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelsize": size.font_pdf_pt,
        "xtick.labelsize": size.font_pdf_pt,
        "ytick.labelsize": size.font_pdf_pt,
        "legend.fontsize": size.font_pdf_pt,
        "pdf.fonttype": 42,
        "savefig.transparent": False,
    }


def render_curves(
    boards: Sequence[BoardPanel], caps: Sequence[Fraction], size: FigureSize, output: Path,
    *, cap_unit: str = "points",
    zoom_percent_ticks: Mapping[tuple[str, Fraction], Sequence[float]] | None = None,
) -> None:
    """Draw steps at integer budgets, counting failures in the denominator."""
    if not boards or not 1 <= len(caps) <= 3:
        raise ValueError("Provide boards and 1–3 chosen caps per figure")
    if any(cap not in board.cases.caps for board in boards for cap in caps):
        raise ValueError("The requested cap is not in each board's cases")
    if output.suffix != ".pdf":
        raise ValueError("Use a vector PDF output path")
    if cap_unit not in ("points", "percent_headroom"):
        raise ValueError(f"Unrecognized cap unit {cap_unit!r}")
    curves = {(i, cap): [row.cases.reachability(rule, cap) for rule in RULES]
              for i, row in enumerate(boards) for cap in caps}
    unknown = any(reach.has_band for curves_for_panel in curves.values() for reach in curves_for_panel)
    if zoom_percent_ticks is not None:
        expected = {(row.name, cap) for row in boards for cap in caps}
        if len(expected) != len(curves) or set(zoom_percent_ticks) != expected:
            raise ValueError("Zoom scales require explicit ticks for every distinct panel")
        for (i, cap), rr in curves.items():
            pp = tuple(zoom_percent_ticks[boards[i].name, cap])
            if (len(pp) < 2 or pp[0] != 0 or not 0 < pp[-1] <= 100
                    or not all(a < b for a, b in zip(pp, pp[1:]))):
                raise ValueError(f"Zoom scale must have increasing absolute percentages from zero: {pp!r}")
            if any(reach.possible[-1] * 100 / reach.n > pp[-1] for reach in rr):
                raise ValueError(f"Zoom scale excludes a certified or possible win in {boards[i].name} at {cap}")
    with plt.rc_context(plot_rc(size)):
        fig = plt.figure(
            figsize=(size.width_in, 1.42 * len(boards) + 0.64), layout="constrained"
        )
        try:
            gs = fig.add_gridspec(
                len(boards) + 1,
                len(caps),
                height_ratios=[0.24 + 0.12 * unknown] + [1.0] * len(boards),
            )
            ax_legend = fig.add_subplot(gs[0, :])
            ax_legend.set_axis_off()
            handles = [
                Line2D([], [], label=rule.title(), **_RULE_STYLE[rule]) for rule in RULES
            ]
            if unknown:
                handles += [Line2D([], [], color=".55", alpha=0.30, linewidth=6,
                                    label="Optimization bounds")]
            ax_legend.legend(handles=handles, ncols=len(handles), frameon=False, loc="center")
            for i, board in enumerate(boards):
                m = board.cases.m
                # Reserve a sliver at each edge to show jumps at k=0 and k=m.
                x = [-0.023 * m, *range(m + 1), m * 1.027]
                for j, cap in enumerate(caps):
                    ax = fig.add_subplot(gs[i + 1, j])
                    for rule, reach in zip(RULES, curves[i, cap], strict=True):
                        lo = [0, *(v / reach.n for v in reach.certified), reach.certified[-1] / reach.n]
                        if reach.has_band:
                            hi = [0, *(v / reach.n for v in reach.possible), reach.possible[-1] / reach.n]
                            ax.fill_between(x, lo, hi, step="post", alpha=0.12,
                                            color=_RULE_STYLE[rule]["color"], linewidth=0)
                        ax.step(x, lo, where="post", **_RULE_STYLE[rule])
                    ax.set_xlim(x[0], x[-1])
                    ax.set_xticks(_ticks(m))
                    if zoom_percent_ticks is None:
                        ax.set_ylim(-0.035, 1.05)
                        ax.set_yticks([0, 0.5, 1])
                        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                    else:
                        pp = zoom_percent_ticks[board.name, cap]
                        top = pp[-1] / 100
                        ax.set_ylim(-0.035 * top, 1.05 * top)
                        ax.set_yticks([p / 100 for p in pp], [f"{p:g}%" for p in pp])
                    ax.set_axisbelow(True)
                    ax.grid(axis="y", color=".86", linewidth=0.55)
                    ax.tick_params(length=2.5, pad=2.2, labelleft=j == 0 or zoom_percent_ticks is not None)
                    if i == 0:
                        units = " point" if cap == 1 else " points"
                        if cap_unit == "percent_headroom":
                            units = "% headroom"
                        ax.set_title(f"{cap_text(cap)}{units}")
                    if j == 0:
                        ax.set_ylabel(f"{board.name}\n(n = {len(board.cases.entrants)})")
            fig.supxlabel("Budget (number of tasks)", fontsize=size.font_pdf_pt)
            fig.supylabel("Entrants reaching sole first", fontsize=size.font_pdf_pt)
            output.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(output, metadata={"CreationDate": None, "ModDate": None})
        finally:
            plt.close(fig)


_TEX_ESCAPES = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def tex_escape(s: str) -> str:
    return "".join(_TEX_ESCAPES.get(c, c) for c in s)


def paired_tabular(
    boards: Sequence[BoardPanel], caps: Sequence[Fraction],
    pairs: Sequence[tuple[str, str]] = tuple(combinations(RULES, 2)),
) -> str:
    """A full-width fragment; wrapping/captioning belong to the report."""
    if not boards or not caps or not pairs:
        raise ValueError("Need at least one board, cap and rule pair for paired counts")
    cols = tuple(Pair)
    show_board, show_pair = len(boards) > 1, len(pairs) > 1
    prefix = (["Board"] if show_board else []) + ["Cap"] + (["A vs. B"] if show_pair else []) + ["$n$"]
    h = len(prefix)
    spec = ("l" if show_board else "") + "r" + ("l" if show_pair else "") + "r" * 8
    lines = [
        "% Generated from matched, same-entrant cases; requires booktabs.",
        r"\begingroup\setlength{\tabcolsep}{3.5pt}",
        rf"\begin{{tabular}}{{@{{}}{spec}@{{}}}}",
        r"\toprule",
        "& " * h + r"\multicolumn{3}{c}{Both reachable} & \multicolumn{4}{c}{Other outcomes} \\",
        rf"\cmidrule(lr){{{h + 1}-{h + 3}}}\cmidrule(l){{{h + 4}-{h + 7}}}",
        " & ".join(prefix + ["A fewer", "Tied", "B fewer", "Only A", "Only B", "Neither", "Unclear"]) + r" \\",
        r"\midrule",
    ]
    for i, board in enumerate(boards):
        if i:
            lines.append(r"\addlinespace")
        for j, cap in enumerate(caps):
            if j:
                lines.append(r"\addlinespace[2pt]")
            for g, (a, b) in enumerate(pairs):
                counts = board.cases.paired(a, b, cap)
                values = ([tex_escape(board.name) if j == g == 0 else ""] if show_board else [])
                values.append(cap_text(cap) if g == 0 else "")
                if show_pair:
                    values.append(f"{a.title()}--{b.title()}")
                values += [str(len(board.cases.entrants))] + [str(counts[col]) for col in cols]
                lines.append(" & ".join(values) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    return "\n".join(lines) + "\n"
