"""Native LaTeX fragments; table separators and TeX notation are not data.

All numeric arguments are reader-facing reductions of the checked analysis
artifacts. Float environments, captions and references belong to the report.
"""

from __future__ import annotations

from dataclasses import dataclass
from numbers import Integral

import numpy as np

from .encoding import effort_quantiles_pp, marked_breadths


_TEX = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$',
        '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
        '^': r'\textasciicircum{}'}


def tex(text):
    return ''.join(_TEX.get(c, c) for c in str(text))


def _tabular(columns, headers, body):
    return '\n'.join([
        '% Generated from verified analysis artifacts; do not edit manually.',
        r'\begingroup', r'\small', r'\setlength{\tabcolsep}{4pt}',
        r'\begin{tabular}{@{}' + columns + r'@{}}', r'\toprule', *headers,
        r'\midrule', *body, r'\bottomrule', r'\end{tabular}', r'\endgroup', '',
    ])


def _row(*cells):
    return ' & '.join(str(x) for x in cells) + r' \\'


@dataclass(frozen=True)
class EffortRow:
    board: str
    d: int
    mean_cost: np.ndarray   # unit-scale total gains on fixed challenger rows
    median_cost: np.ndarray


def effort_table(rows):
    """Absolute actual-rival effort at c=10 pp and k=ceil(d/4), all challengers.

    The adapter verifies the slice and data scope. Numbers shown are total pp,
    not average pp per task. Columns display median [Q1, Q3] on shared finite N.
    """
    body = []
    for row in rows:
        if row.d <= 0:
            raise ValueError('Invalid task count.')
        n, qs = effort_quantiles_pp(row.mean_cost, row.median_cost)
        summary = ['--']*3 if qs is None else [
            f'{md:.2f} [{lo:.2f}, {hi:.2f}]' for lo, md, hi in qs
        ]
        body.append(_row(tex(row.board), (row.d+3)//4,
                         f'{n:,}/{len(row.mean_cost):,}', *summary))
    if not body:
        raise ValueError('No verified scorecard inputs.')
    headings = _row('Scorecard', '$k$', 'Finite pairs', 'Mean rule', 'Median rule',
                    r'Paired $\Delta$')
    return _tabular('lrrrrr', [headings], body)


@dataclass(frozen=True)
class GapPersistence:
    board: str
    d: int
    n: int
    cubes: np.ndarray  # (locked breadth, actual outcome, mean deficit outcome, median deficit outcome)


def persistence_table(boards):
    """Exact persistent/actual-exclusive counts. Do not compute a 0/0 rate."""
    body = []
    for board in boards:
        cubes = np.asarray(board.cubes)
        ks = marked_breadths(board.d)
        if (cubes.shape != (len(ks), 4, 4, 4) or cubes.dtype.kind not in 'iu'
                or np.any(cubes < 0) or np.any(cubes.sum(axis=(1, 2, 3)) != board.n)):
            raise ValueError('Require checked fixed-cohort integer transition cubes.')
        if body:
            body.append(r'\addlinespace')
        for r, (k, cube) in enumerate(zip(ks, cubes, strict=True)):
            cells = []
            for i in (1, 2):
                denominator = cube[i, :, :].sum()
                cells.append(f'{cube[i, i, i]:,}/{denominator:,}' if denominator else '--')
            body.append(_row(tex(board.board) if r == 0 else '', k, *cells))
    if not body:
        raise ValueError('No verified transition counts.')
    return _tabular('lrrr', [_row('Scorecard', '$k$', 'Mean only persists',
                                'Median only persists')], body)


@dataclass(frozen=True)
class TargetingCell:
    k: int
    mean_oracle_n: int
    median_oracle_n: int
    mean_uniform: float       # probability averaged over the fixed population
    median_uniform: float
    median_minus_mean: float  # paired probability difference from analysis
    exact: bool               # both rules exact; sampled estimates supply all 3 MCSEs
    mean_mcse: float | None = None
    median_mcse: float | None = None
    difference_mcse: float | None = None


@dataclass(frozen=True)
class TargetingScope:
    board: str
    cohort: str
    d: int
    n: int
    cells: tuple[TargetingCell, ...]


def _pct(p):
    x = 100*p
    if x != 0 and abs(x) < .005:
        return '$<0.005$' if x > 0 else '$>-0.005$'
    return f'{x:.2f}'


def _uniform_pct(p, se, mark_exact):
    if se is None:
        return _pct(p) + (r'$^{\mathrm{E}}$' if mark_exact else '')
    return _pct(p) + r' $\pm$ ' + _pct(se)


def targeting_table(scopes):
    """Display fixed-population percents and paired difference in percentage points.

    Expected slice c=10 pp and average budget 1 pp/task. Positive differences
    favor the median. Oracle results are deterministic; its gap from a sampled
    uniform marginal has the same MCSE as that marginal. When methods mix,
    superscript E marks exact support calculations.
    """
    scopes = tuple(scopes)
    any_sampled = any(not c.exact for s in scopes for c in s.cells)
    body = []
    for scope in scopes:
        if scope.n < 1 or tuple(c.k for c in scope.cells) != marked_breadths(scope.d):
            raise ValueError('Require positive N and the complete ordered marked breadths.')
        if body:
            body.append(r'\addlinespace')
        group = tex(f'{scope.board} · {scope.cohort} · N = {scope.n:,}')
        body.append(r'\multicolumn{6}{@{}l}{\textit{' + group.replace(' · ', '\\enspace ') + r'}} \\')
        for c in scope.cells:
            n_m, n_h = c.mean_oracle_n, c.median_oracle_n
            if any(not isinstance(v, Integral) or not 0 <= v <= scope.n for v in (n_m, n_h)):
                raise ValueError('Oracle counts must be integral and inside their denominator.')
            m, h, dm = c.mean_uniform, c.median_uniform, c.median_minus_mean
            if not (0 <= m <= n_m/scope.n+1e-12 and 0 <= h <= n_h/scope.n+1e-12
                    and np.isclose(dm, h-m, atol=1e-12, rtol=0)):
                raise ValueError('Uniform marginals cannot exceed oracle or disagree with paired difference.')
            errors = c.mean_mcse, c.median_mcse, c.difference_mcse
            if c.exact and any(e is not None for e in errors):
                raise ValueError('Exact supports do not have sampling errors.')
            if not c.exact and any(e is None or not np.isfinite(e) or e < 0 for e in errors):
                raise ValueError('Sampled supports require marginal and paired errors.')
            body.append(_row(c.k, _pct(n_m/scope.n), _uniform_pct(m, errors[0], any_sampled),
                             _pct(n_h/scope.n), _uniform_pct(h, errors[1], any_sampled),
                             _uniform_pct(dm, errors[2], any_sampled)))
    if not body:
        raise ValueError('No verified support baseline inputs.')
    headings = [
        _row('', r'\multicolumn{2}{c}{Mean}', r'\multicolumn{2}{c}{Median}', 'Median $-$ mean'),
        r'\cmidrule(lr){2-3}\cmidrule(lr){4-5}',
        _row('$k$', 'Oracle', 'Uniform', 'Oracle', 'Uniform', 'Uniform (pp)'),
    ]
    return _tabular('rrrrrr', headings, body)
