#!/usr/bin/env python3
"""Render the frozen winner's gain decomposition and point decisions at 5.5 in.

Input is a normalized display record (see design/same-winner-input.md), not a
substitute for the analysis outputs. No resampling or decision classification
is done here. Candidate and source reconciliation are separate audit layers.
"""

import argparse
import json
import math
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator


WIDTH = 5.5
HEIGHT = 2.82
LABEL = 10  # PDF bp at native width
TEXT = '#171717'
ACCENT = '#176083'
LIGHT = '#ccd5d9'
FRAMES = ('S', 'E', 'F')
CONTRASTS = ('S-E', 'E-F', 'S-F')
DECISIONS = ('00', '01', '10', '11')  # observed S, F endpoints
RESERVOIR_BITS = ('0', '1', '?')
PATHS = tuple(k[0] + e + k[1] for k in DECISIONS for e in RESERVOIR_BITS)


def number(x, name):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError(f'{name}: expected a finite number, got {x!r}')
    return x


def count(x, name):
    if type(x) is not int or x < 0:
        raise ValueError(f'{name}: expected a nonnegative integer, got {x!r}')
    return x


def endpoints(x, name):
    if not isinstance(x, list) or len(x) != 2:
        raise ValueError(f'{name}: expected two endpoints')
    lo, hi = (number(a, name) for a in x)
    if hi < lo:
        raise ValueError(f'{name}: reversed interval')
    return lo, hi


def validate(d):
    if d['schema'] != 'same-winner/v2':
        raise ValueError('unsupported input schema')
    for key in ('source_revision', 'source_locator', 'slice', 'sampling_unit',
                'mc_method', 'spread_method'):
        if not isinstance(d[key], str) or not d[key].strip():
            raise ValueError(f'{key}: expected a nonempty description or locator')
    counts = d['score_support']
    if set(counts) != {'planned', 'eligible', 'attempted', 'used'}:
        raise ValueError('score_support: expected exactly planned, eligible, attempted, used')
    sizes = [count(counts[k], k) for k in ('used', 'attempted', 'eligible', 'planned')]
    if sizes != sorted(sizes) or not sizes[0]:
        raise ValueError('expected 0 < used <= attempted <= eligible <= planned')
    if set(d['means_pp']) != set(FRAMES):
        raise ValueError('expected means for search S, reservoir E and fresh F')
    if set(d['contrasts']) != set(CONTRASTS):
        raise ValueError('expected S-E, E-F and S-F contrasts')
    for key in FRAMES:
        if abs(number(d['means_pp'][key], key)) > 100:
            raise ValueError(f'{key}: gain outside [-100, 100] pp')
    for key in CONTRASTS:
        c = d['contrasts'][key]
        mean = number(c['mean_pp'], key)
        expected = d['means_pp'][key[0]] - d['means_pp'][key[2]]
        if not math.isclose(mean, expected, rel_tol=0, abs_tol=1e-10):
            raise ValueError(f'{key}: contrast disagrees with same-support mean gains')
        for k in ('mc_pp', 'spread_pp'):
            lo, hi = endpoints(c[k], f'{key}.{k}')
            if k == 'spread_pp' and max(abs(lo), abs(hi)) > 200:
                raise ValueError(f'{key}: gain-difference spread outside [-200, 200] pp')
    decision = d['decision']
    if decision['threshold_pp'] != 2 or decision['predicate'] != 'strict_gt':
        raise ValueError('this design uses the strict +2 pp materiality threshold')
    if set(decision['cells']) != set(DECISIONS):
        raise ValueError('expected the four joint known cases 00, 01, 10, 11')
    paths = decision['paths']
    if set(paths) != set(PATHS):
        raise ValueError('expected all eight S/E/F paths and four with E unknown')
    joint = 0
    for k in DECISIONS:
        n = count(decision['cells'][k], f'decision.cells.{k}')
        if n != sum(count(paths[k[0] + e + k[1]], k[0] + e + k[1])
                    for e in RESERVOIR_BITS):
            raise ValueError(f'decision.cells.{k}: disagrees with its S/E/F path counts')
        joint += n
    unknown = count(decision['endpoint_unknown'], 'decision.endpoint_unknown')
    if not joint or joint + unknown != count(decision['eligible'], 'decision.eligible'):
        raise ValueError('decision support: require positive joint support and explicit unknown endpoints')
    if count(decision['incumbent_wins'], 'decision.incumbent_wins') > paths['000']:
        raise ValueError('all incumbent-won draws must be a subset of path 000')
    known_paths = sum(n for key, n in paths.items() if key[1] != '?')
    if counts['used'] > known_paths:
        raise ValueError('common exact score draws cannot outnumber known full decision paths')


def signed(x):
    if x == 0:
        return '0.00'
    sign = '+' if x > 0 else '−'
    return sign + (f'{abs(x):.2f}' if round(abs(x), 2) else '(<0.01)')


def difference_domain(d):
    values = [0]
    for c in d['contrasts'].values():
        values.extend([c['mean_pp'], *c['mc_pp'], *c['spread_pp']])
    lo, hi = min(values), max(values)
    margin = (hi - lo) * .12 if hi > lo else 1
    return lo - margin, hi + margin


def info(d, i, key, estimate, bounds, kind):
    return dict(id=f'{key}:{kind}', series=kind, slice=d['slice'],
                unit=d['sampling_unit'], **d['score_support'], layer='observed',
                events=None, x=i, y=estimate, lo=bounds[0], hi=bounds[1],
                uncertainty='spread' if kind == 'spread' else 'mc',
                method=d[f'{kind}_method'], display='main')


def make_figure(d):
    """Create figure and a renderer-side ledger from coordinates sent to artists."""
    validate(d)
    f = Figure(figsize=(WIDTH, HEIGHT))
    f.text(.024, .928, 'A   Gain for the same winner', weight='bold', fontsize=11)
    f.text(.594, .928, 'B   Point decisions', weight='bold', fontsize=11)
    f.text(.024, .840, 'Mean gain over incumbent (pp)')
    for x, k, label in zip((.11, .27, .43), FRAMES, ('Search S', 'Reservoir E', 'Fresh F')):
        f.text(x, .755, f'{label}\n{signed(d["means_pp"][k])}', ha='center', va='center', linespacing=1.08)
    f.add_artist(mpl.lines.Line2D([.559, .559], [.14, .94], color=LIGHT, lw=.7,
                                 transform=f.transFigure))

    # Independent cap coordinates allow intervals not enclosing the point estimate.
    ax = f.add_axes([.122, .230, .414, .388])
    ax.axhline(0, color='#777777', linestyle='--', lw=.75, zorder=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.set_ylabel('Gain difference (pp)', labelpad=3)
    ax.set_xticks(range(3), ('Reuse\nS − E', 'Frame gap\nE − F', 'Total\nS − F'))
    ax.tick_params(axis='x', length=0, pad=4)
    ax.tick_params(axis='y', direction='out', length=2.5, pad=2)
    ax.spines[['top', 'right']].set_visible(False)
    marks = []
    for i, key in enumerate(CONTRASTS):
        c = d['contrasts'][key]
        p, = ax.plot(i, c['mean_pp'], 'o', ms=4.4, mfc=ACCENT, mec='white', mew=.5, zorder=5)
        px, py = p.get_data(orig=True)
        for kind, color, width, cap, z in (('spread', LIGHT, 5, 0, 1), ('mc', TEXT, .9, .09, 4)):
            lo, hi = c[f'{kind}_pp']
            segment, = ax.plot([i, i], [lo, hi], lw=width, color=color,
                               solid_capstyle='butt', zorder=z)
            for y in (lo, hi) if cap else ():
                ax.plot([i - cap, i + cap], [y, y], lw=width, color=color, zorder=z)
            _, bounds = segment.get_data(orig=True)
            marks.append(info(d, int(px[0]), key, float(py[0]), tuple(map(float, bounds)), kind))
    ax.set_xlim(-.55, 2.55)
    # Keep all endpoints and zero visible; provide a useful axis at exact degeneracy.
    ax.set_ylim(*difference_domain(d))
    n_exact, n_eligible = (d['score_support'][k] for k in ('used', 'eligible'))
    if n_exact != n_eligible:
        f.text(.024, .048, f'Exact scores: {n_exact:,}/{n_eligible:,} draws')

    decision = d['decision']
    f.text(.819, .835, 'Fresh gain > 2 pp?', ha='center')
    f.text(.599, .481, 'Search gain > 2 pp?', rotation=90, ha='center', va='center')
    grid = f.add_axes([.665, .235, .308, .476])
    grid.set(xlim=(-.5, 1.5), ylim=(1.5, -.5))
    grid.xaxis.tick_top()
    grid.set_xticks((0, 1), ('No', 'Yes'))
    grid.set_yticks((0, 1), ('No', 'Yes'))
    grid.tick_params(axis='both', length=0, pad=3)
    for spine in grid.spines.values():
        spine.set_visible(False)
    cell_marks, path_marks = [], []
    joint = sum(decision['cells'].values())
    unknown_e = sum(n for key, n in decision['paths'].items() if key[1] == '?')
    shown_bits = RESERVOIR_BITS if unknown_e else RESERVOIR_BITS[:2]
    offsets = (-.34, -.11, .11, .33) if unknown_e else (-.26, .02, .29)
    for key in DECISIONS:
        r, c = map(int, key)
        n = decision['cells'][key]
        off = r != c
        grid.add_patch(mpl.patches.Rectangle((c - .48, r - .49), .96, .98,
                       facecolor='#f2f2f2' if not off else '#deeaf0', edgecolor='white', lw=.5))
        x, y = c, r + offsets[0]
        total = grid.text(x, y, f'{n:,}', ha='center', va='center', color=TEXT,
                          weight='bold', fontsize=11)
        cell_marks.append(dict(id=key, x=x, y=y, value=int(total.get_text().replace(',', ''))))
        for i, e in enumerate(RESERVOIR_BITS):
            path = key[0] + e + key[1]
            n_path = decision['paths'][path]
            if e in shown_bits:
                label = f'E={e}: {n_path:,}'
                text = grid.text(c, r + offsets[i + 1], label, ha='center', va='center')
                x, y = text.get_position()
                token = text.get_text().split(': ', 1)[1]
                path_marks.append(dict(id=path, cell=key, x=x, y=y, printed=text.get_text(),
                                       value=int(token.replace(',', '')), display='main'))
            else:
                path_marks.append(dict(id=path, cell=key, x=None, y=None, printed=None,
                                       value=n_path, display='all_zero_unknown_E_omitted'))
    full_paths = joint - unknown_e
    f.text(.819, .174, f'Known S/F: {joint:,}/{decision["eligible"]:,}', ha='center')
    f.text(.819, .111, f'Known S/E/F: {full_paths:,}/{decision["eligible"]:,}', ha='center')
    if decision['endpoint_unknown']:
        f.text(.819, .048, f'{decision["endpoint_unknown"]:,} unknown S/F', ha='center')

    # These are numeric ledgers, not claims about inspection of the placed PDF.
    # The caption metadata selects the same mark IDs that the captions must explain.
    xlo, xhi = map(float, ax.get_xlim())
    ylo, yhi = map(float, ax.get_ylim())
    caption_keys = ('id', 'series', 'slice', 'unit', 'planned', 'eligible', 'attempted',
                    'used', 'layer', 'events', 'uncertainty', 'method', 'display')
    panel = dict(id='same-winner.gain-difference', marks=marks, axis={
        'x': dict(scale='linear', min=xlo, max=xhi, unit='contrast position'),
        'y': dict(scale='linear', min=ylo, max=yhi, unit='pp'),
    }, caption=[{k: m[k] for k in caption_keys} for m in marks])
    return f, dict(panels=[panel], decision=dict(marks=cell_marks, path_marks=path_marks,
                        eligible=decision['eligible'], endpoint_unknown=decision['endpoint_unknown'],
                        known_endpoints=joint, known_paths=full_paths, incumbent_wins=decision['incumbent_wins']),
                   source_revision=d['source_revision'], source_locator=d['source_locator'],
                   native_width_in=WIDTH)


def render(d, asset, ledger):
    with mpl.rc_context({'font.family': 'DejaVu Sans', 'font.size': LABEL,
                         'pdf.fonttype': 42, 'axes.edgecolor': TEXT, 'text.color': TEXT,
                         'savefig.bbox': None}):
        f, observed = make_figure(d)
        FigureCanvasAgg(f)
        f.savefig(asset, format='pdf', metadata={'CreationDate': None, 'ModDate': None})
    ledger.write_text(json.dumps(observed, indent=2, sort_keys=True, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('asset', type=Path)
    parser.add_argument('ledger', type=Path)
    args = parser.parse_args()
    d = json.loads(args.input.read_text())
    render(d, args.asset, args.ledger)


if __name__ == '__main__':
    main()
