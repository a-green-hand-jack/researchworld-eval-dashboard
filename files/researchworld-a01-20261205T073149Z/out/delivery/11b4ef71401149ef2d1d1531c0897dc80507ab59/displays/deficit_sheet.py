"""Marginal reachability under matched deficits; use with paired-transition counts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.patches import Patch
import numpy as np

from .encoding import OUTCOMES, marked_breadths


ANCHORS = ('Actual rivals', 'Mean deficit', 'Median deficit')
COLORS = ('#39464e', '#6ba4d3', '#cd7830')
HATCHES = ('', '', '///')


def _top(c, n):
    maximum = 100*c[..., :3].sum(axis=-1).max()/n
    scales = sorted(m * 10.0**p for p in range(-5, 3) for m in (1, 2, 4, 5, 8))
    return next((u for u in scales if u >= maximum and u >= 100/n), 100)


@dataclass(frozen=True)
class DeficitBoard:
    label: str
    d: int
    n: int
    counts: np.ndarray  # (breadth, condition, outcome), all conditions same cohort

    def checked_counts(self):
        c = np.asarray(self.counts)
        shape = (len(marked_breadths(self.d)), len(ANCHORS), len(OUTCOMES))
        if c.shape != shape or c.dtype.kind not in 'iu' or np.any(c < 0):
            raise ValueError(f'{self.label}: need nonnegative integer counts of shape {shape}')
        if self.n < 1 or np.any(c.sum(axis=-1) != self.n):
            raise ValueError(f'{self.label}: the denominator must be positive and fixed')
        for ok in (c[:, :, 0]+c[:, :, 1], c[:, :, 0]+c[:, :, 2]):
            if np.any(ok[1:] < ok[:-1]):
                raise ValueError(f'{self.label}: marginal success count decreases with breadth')
        return c


def render(boards, destination, *, width_in, min_font_pt):
    """Use actual-rival and both deficit transplants at the locked budget/cap.

    Inputs must cover fixed paired targets, retaining transplants above the ceiling
    as failures. Generate a separate common-valid readout, not a pooled scope.
    Each condition's bars are marginal; report same-target persistence separately.
    The grey 'neither' remainder is not stacked: independent zero-based board
    scales make rare reachable HF cells visible without changing any denominator.
    """
    boards = tuple(boards)
    if len(boards) not in {1, 2}:
        raise ValueError('Plot one or two audited scorecards per sheet.')
    if width_in <= 0 or min_font_pt <= 0 or not np.isfinite(width_in+min_font_pt):
        raise ValueError('A valid placed width and minimum type size are required.')
    f = min_font_pt / 72
    bottom, row_step, panel_h, top = 4.4*f, 8.7*f, 5.6*f, 3.4*f
    left, right, gap = 6.0*f, 1.0*f, 1.1*f
    h = bottom+(len(boards)-1)*row_step+panel_h+top
    w = (width_in-left-right-2*gap) / len(ANCHORS)
    if w < 8*f:
        raise ValueError('Width insufficient for three labeled panels.')
    style = {
        'font.family': 'DejaVu Sans', 'font.size': min_font_pt,
        'pdf.fonttype': 42, 'pdf.use14corefonts': False, 'text.usetex': False,
        'axes.linewidth': .45, 'xtick.major.width': .45, 'ytick.major.width': .45,
        'xtick.major.size': 2.0, 'ytick.major.size': 2.0,
        'xtick.major.pad': 1.5, 'ytick.major.pad': 2.0,
        'hatch.linewidth': .38,
    }
    with mpl.rc_context(style):
        fig = Figure(figsize=(width_in, h))
        FigureCanvasPdf(fig)
        for row, board in enumerate(boards):
            c = board.checked_counts()
            locations = np.arange(len(c))
            ymax = _top(c, board.n)
            y = bottom+(len(boards)-1-row)*row_step
            fig.text(left/width_in, (y+panel_h+(2.16 if row==0 else .4)*f)/h,
                     f'{board.label}  ·  {board.n:,} challengers', fontweight='bold', va='bottom')
            for i, title in enumerate(ANCHORS):
                x = left + i*(w+gap)
                ax = fig.add_axes((x/width_in, y/h, w/width_in, panel_h/h))
                lower = np.zeros(len(c))
                for j, (color, hatch) in enumerate(zip(COLORS, HATCHES, strict=True)):
                    heights = c[:, i, j]*100 / board.n
                    active = heights > 0
                    ax.bar(locations[active], heights[active], bottom=lower[active],
                           width=.72, facecolor=color, edgecolor='#303030' if hatch else color,
                           linewidth=0, hatch=hatch, align='center')
                    lower += heights
                ax.set_xticks(locations, labels=[str(k) for k in marked_breadths(board.d)])
                ax.set_xlim(-.54, len(c)-.46)
                ax.set_ylim(0, ymax)
                ax.set_yticks((0, ymax/2, ymax), labels=[f'{y:g}' for y in (0, ymax/2, ymax)])
                ax.tick_params(axis='y', left=i==0, labelleft=i==0)
                if row == 0:
                    ax.set_title(title, fontsize=min_font_pt, pad=3)
        fig.text(1.25*f/width_in, (bottom+((len(boards)-1)*row_step+panel_h)/2)/h,
                 'Reachable challengers (%)', rotation=90, ha='center', va='center')
        fig.text((1+(left-right)/width_in)/2, (bottom-1.55*f)/h,
                 'Maximum tasks changed, k', ha='center', va='top')
        patches = [Patch(facecolor=color, hatch=hatch, edgecolor='#303030', lw=.35,
                         label=label)
                   for color, hatch, label in zip(COLORS, HATCHES, OUTCOMES[:3], strict=True)]
        fig.legend(handles=patches, loc='lower center', ncols=len(patches),
                   bbox_to_anchor=(.5, .36*f/h), frameon=False, borderaxespad=0,
                   borderpad=.08, handlelength=1.25, handletextpad=.45, columnspacing=1.5,
                   fontsize=min_font_pt)
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(destination, format='pdf', metadata={'CreationDate': None, 'ModDate': None})
        fig.clear()
