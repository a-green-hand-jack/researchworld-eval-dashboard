"""Full-k actual-rival reachability sheet from audited integer outcome counts.

No implicit inputs or sample data. The invoking driver must pass the primary
paired challenger cells computed on the fixed roster at the 10 pp cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.colors import ListedColormap, PowerNorm
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
import numpy as np

from .encoding import BUDGETS_PP_PER_TASK, OUTCOMES


NO_OUTCOME_COLOR = '#ededed'


@dataclass(frozen=True)
class BoardSheet:
    label: str
    n: int
    d: int
    counts: np.ndarray  # (normalized-budget row, k, outcome), checked integer counts

    def checked_counts(self):
        c = np.asarray(self.counts)
        shape = (len(BUDGETS_PP_PER_TASK), self.d + 1, len(OUTCOMES))
        if c.shape != shape or c.dtype.kind not in 'iu' or np.any(c < 0):
            raise ValueError(f'{self.label}: need nonnegative integer counts of shape {shape}')
        if self.d < 1 or self.n < 1 or np.any(c.sum(axis=-1) != self.n):
            raise ValueError(f'{self.label}: invalid task count or varying/incorrect denominator')
        for ok in (c[:, :, 0] + c[:, :, 1], c[:, :, 0] + c[:, :, 2]):
            if np.any(ok[:, 1:] < ok[:, :-1]) or np.any(ok[1:] < ok[:-1]):
                raise ValueError(f'{self.label}: marginal success count decreases with budget')
        return c


def _ticks(d):
    # Four tick labels at most; all ticks denote integer task counts.
    if d <= 3:
        return range(d+1)
    if d <= 9:
        return (0, d//3, (2*d)//3, d)
    step = max(5, 5 * round(d / 15))
    return (0, step, 2*step, d) if 2*step < d else (0, d//2, d)


def render(sheets, destination, *, width_in, min_font_pt):
    """Render one independently scaled horizontal axis per board, at placed width.

    Main-text use at full text width. All type is at least min_font_pt in PDF
    points at native width. The built manuscript still needs reading-scale QA.
    """
    sheets = tuple(sheets)
    if not sheets or len(sheets) > 2:
        raise ValueError('Use one or two boards per sheet.')
    if not np.isfinite(width_in) or not np.isfinite(min_font_pt) or min_font_pt <= 0:
        raise ValueError('A valid placed width and minimum type size are required.')
    font_in = min_font_pt / 72
    left, right, gap = 6.15*font_in, 1.15*font_in, 1.1*font_in
    panel_w = (width_in-left-right-3*gap) / 4
    if panel_w + 1e-9 < 7.25*font_in:
        raise ValueError('Placed width too narrow for a readable four-outcome sheet; split panels.')
    bottom, panel_h, row_step, top = 5.1*font_in, 8.0*font_in, 10.8*font_in, 3.45*font_in
    height = bottom + row_step*(len(sheets)-1) + panel_h + top
    style = {
        'font.family': 'DejaVu Sans', 'font.size': min_font_pt,
        'mathtext.fontset': 'dejavusans', 'pdf.fonttype': 42,
        'pdf.use14corefonts': False, 'text.usetex': False,
        'axes.linewidth': .45, 'xtick.major.width': .45, 'ytick.major.width': .45,
        'xtick.major.size': 2.0, 'ytick.major.size': 2.0,
        'xtick.major.pad': 1.5, 'ytick.major.pad': 2.0,
    }
    with mpl.rc_context(style):
        fig = Figure(figsize=(width_in, height))
        FigureCanvasPdf(fig)
        cmap = ListedColormap(mpl.colormaps['Blues'](np.linspace(.32, .95, 256)))
        cmap = cmap.with_extremes(bad=NO_OUTCOME_COLOR)
        norm = PowerNorm(.45, vmin=0, vmax=100)
        for row, sheet in enumerate(sheets):
            counts = sheet.checked_counts()
            y = bottom + (len(sheets) - 1 - row) * row_step
            fig.text(left/width_in, (y+panel_h+(2.2 if row == 0 else .35)*font_in)/height,
                     f'{sheet.label}  ·  {sheet.d} tasks  ·  {sheet.n:,} challengers',
                     fontweight='bold', va='bottom')
            for i, title in enumerate(OUTCOMES):
                x = left + i * (panel_w + gap)
                ax = fig.add_axes((x/width_in, y/height, panel_w/width_in, panel_h/height))
                cell = counts[..., i]
                pct = np.ma.masked_where(cell == 0, 100 * cell / sheet.n)
                ax.pcolormesh(np.arange(sheet.d+2)-.5, np.arange(cell.shape[0]+1)-.5,
                              pct, shading='flat', cmap=cmap, norm=norm,
                              edgecolors='face', linewidth=.13, antialiased=False)
                # The top row is a separate no-total-cap slice, not a numeric 7th budget.
                ax.axhline(cell.shape[0]-1.5, lw=.55, c='#333333')
                ax.axhspan(1.5, 2.5, ls='--', lw=.5, edgecolor='#242424',
                           facecolor='none', clip_on=False)
                ax.set_xticks(_ticks(sheet.d))
                ax.set_xlim(-.5, sheet.d+.5)
                ax.set_ylim(-.5, cell.shape[0]-.5)
                ax.set_yticks(np.arange(cell.shape[0]))
                ax.set_yticklabels([f'{b:g}' if np.isfinite(b) else '∞'
                                    for b in BUDGETS_PP_PER_TASK])
                if i:
                    ax.tick_params(axis='y', left=False, labelleft=False)
                if row == 0:
                    ax.set_title(title, fontsize=min_font_pt, pad=3)
        fig.text(1.0*font_in/width_in, (bottom+(height-bottom-top)/2)/height,
                 'Average budget (pp per task)', va='center', ha='center', rotation=90)
        fig.text((1+(left-right)/width_in)/2, (bottom-1.55*font_in)/height,
                 'Maximum tasks changed, k', ha='center', va='top')
        zero_x = left / width_in
        zero_y = 1.45 * font_in / height
        fig.add_artist(Rectangle((zero_x, zero_y), .67*font_in/width_in, .67*font_in/height,
                                 transform=fig.transFigure, facecolor=NO_OUTCOME_COLOR,
                                 edgecolor='#333333', lw=.45))
        fig.text((left+.85*font_in)/width_in, zero_y, '0 challengers', va='bottom')
        cbar_x = left+21*font_in
        fig.text((cbar_x-1.2*font_in)/width_in, zero_y, 'Share of challengers',
                 ha='right', va='bottom')
        cbar_ax = fig.add_axes((cbar_x/width_in, zero_y,
                               (width_in-cbar_x-1.7*font_in)/width_in, .67*font_in/height))
        cbar = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cbar_ax,
                            orientation='horizontal')
        cbar.solids.set_rasterized(False)
        cbar.solids.set_edgecolor('face')
        cbar.solids.set_linewidth(.17)
        cbar.ax.xaxis.set_major_locator(FixedLocator([1, 10, 50, 100]))
        cbar.ax.xaxis.set_major_formatter(FuncFormatter(lambda p, _: f'{p:g}%'))
        cbar.ax.xaxis.set_minor_locator(NullLocator())
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(destination, format='pdf', metadata={'CreationDate': None, 'ModDate': None})
        fig.clear()
