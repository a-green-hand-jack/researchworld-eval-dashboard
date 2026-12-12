"""Plot raw exact gap and sup-norm error, retaining zero and every valid fit."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from .check_pdf import check_pdf
from .sources import CORE_CELLS, DS, MODEL
from .style import BLUE, GRID, MUTED, ORANGE, rc, write_pdf


def _trace(results: Path, ds: str, model: str) -> pd.DataFrame:
    stem = results / 'audit' / f'{ds}-{model}-default'
    fits = pd.read_parquet(stem.with_name(stem.name + '-fits.parquet'),
                           columns=['row', 'cap', 'method', 'valid', 'wrong', 'relative_linf'])
    refs = pd.read_parquet(stem.with_name(stem.name + '-refs.parquet'), columns=['row', 'relative_gap'])
    subset = fits[(fits.cap == 256) & (fits.method == 'leverage') & fits.valid]
    merged = subset.merge(refs, how='left', on='row', validate='many_to_one')
    values = merged[['relative_gap', 'relative_linf']].to_numpy()
    if not len(values) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError(f'cannot plot normalized boundary coordinates for {ds}-{model}')
    if (merged.wrong & (merged.relative_linf < merged.relative_gap / 2)).any():
        raise ValueError(f'wrong signed set inside sufficient-condition region for {ds}-{model}')
    return merged


def _ticks(highest: float) -> list[float]:
    return [0, *[v for v in (.01, .1, 1, 10, 100) if v <= highest]]


def write_joint(results: Path, output: Path, *, width_in: float, minimum_font: float) -> str:
    points = [_trace(results, ds, model) for ds, model in CORE_CELLS]
    xmax = max(.04, 120 * max(p.relative_gap.max() for p in points))
    ymax = max(.025, 120 * max(p.relative_linf.max() for p in points), xmax / 2)
    with rc():
        fig = Figure(figsize=(width_in, 5.9))
        axes = fig.subplots(3, 2, sharex=True, sharey=True).ravel()
        fig.subplots_adjust(left=.135, bottom=.13, right=.985, top=.956, hspace=.43, wspace=.15)
        for i, ((ds, model), ax, p) in enumerate(zip(CORE_CELLS, axes[:5], points, strict=True)):
            ax.set_title(f'{DS[ds]} · {MODEL[model]}', loc='left', fontweight='bold', fontsize='medium', pad=4)
            ax.spines[['right', 'top']].set_visible(False)
            ax.set(xscale='symlog', yscale='symlog', xlim=(0, xmax), ylim=(0, ymax))
            # Use a near-zero linear span in percent units so zeros remain visible.
            ax.set_xscale('symlog', linthresh=.01)
            ax.set_yscale('symlog', linthresh=.01)
            xt, yt = _ticks(xmax), _ticks(ymax)
            ax.set_xticks(xt, [f'{t:g}' for t in xt])
            ax.set_yticks(yt, [f'{t:g}' for t in yt])
            ax.tick_params(axis='x', labelbottom=i in (3, 4), pad=2)
            ax.tick_params(axis='y', labelleft=i % 2 == 0, pad=2)
            ax.set_axisbelow(True)
            ax.grid(color=GRID, lw=.55)
            guide = np.concatenate(([0.], np.geomspace(1e-4, xmax, 160)))
            ax.plot(guide, guide / 2, lw=.85, ls=(0, (4, 3)), color=MUTED, zorder=2)
            good, wrong = p[~p.wrong], p[p.wrong]
            ax.scatter(100 * good.relative_gap, 100 * good.relative_linf, color=BLUE,
                       s=4.5, alpha=.22, linewidth=0, marker='o', clip_on=False, zorder=3)
            ax.scatter(100 * wrong.relative_gap, 100 * wrong.relative_linf, color=ORANGE,
                       s=14, alpha=.8, linewidth=.66, marker='+', clip_on=False, zorder=4)
        fig.supxlabel('Oracle third–fourth magnitude gap (% of reference scale)', y=.045)
        fig.supylabel('Attribution sup-norm error (% of reference scale)', x=.025)
        axes[-1].set_axis_off()
        axes[-1].legend(handles=[
            Line2D([], [], marker='o', ms=4, color=BLUE, ls='none', label='Correct signed set'),
            Line2D([], [], marker='+', ms=6, color=ORANGE, ls='none', label='Wrong signed set'),
            Line2D([], [], ls=(0, (4, 3)), lw=.85, color=MUTED, label='Error = half the gap'),
        ], loc='center left', frameon=False, handlelength=2.0)
        write_pdf(fig, output)
    check_pdf(output, min_tex_pt=minimum_font, width_in=width_in)
    return '\n'.join((r'\begin{figure}[p]', r'\centering',
                      r'\includegraphics[width=\linewidth]{\DisplayRoot/supplement/joint-gap.pdf}',
                      r'\caption{Estimated-vector error and the exact rank boundary. Each point is one valid '
                      r'Leverage fit at the 256-interior cap, with full repeated blocks retained. Scales are '
                      r'symmetric logarithmic with linear spans through 0.01\%, so zero gaps and errors '
                      r'remain visible. A point strictly below the dashed line at positive gap must have '
                      r'the correct signed set; points above it need not be wrong. Conditions are not pooled.}',
                      r'\label{fig:joint-gap}', r'\end{figure}', ''))
