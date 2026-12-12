#!/usr/bin/env python3
"""Check and plot the five controlled proxy/transport regimes at one shared m."""

import argparse
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, MultipleLocator
import numpy as np
import pyarrow.parquet as pq

from prepare_same_winner import close, ensure, load_json
from prepare_audit_table import file_sha


REGIMES = {
    'helpful_stable': 'Helpful / stable', 'helpful_swapped': 'Helpful / swapped',
    'weak_stable': 'Weak / stable', 'weak_swapped': 'Weak / swapped', 'inverted': 'Inverted',
}
METHODS = {'B-CACHE': 'paired', 'B-CACHE-RAW': 'raw', 'B-PROP': 'proportional', 'B-PLAN': 'planned'}
RULES = {'B-CACHE':'signed','B-CACHE-RAW':'single','B-PROP':'joint'}
INTERVAL = '95% pointwise paired percentile bootstrap over independent simulation trials (1999 resamples)'
STEM = 'proxy_allocation_peers'


def choose(rows, **keys):
    selected = [r for r in rows if all(r.get(k) == v for k, v in keys.items())]
    ensure(len(selected) == 1, f'expected one source row for {keys}')
    return selected[0]


def check_delta(stat, baseline, focal, key, draws):
    ensure(len(baseline) == len(focal) == stat['n'] == draws, f'{key}: matched n mismatch')
    base, plan = np.sqrt(np.mean(baseline)), np.sqrt(np.mean(focal))
    ix = np.random.default_rng(np.random.SeedSequence([19746567, draws])).integers(
        0, draws, size=(1999, draws), dtype=np.int32)
    boot = np.sqrt(baseline[ix].mean(axis=1)) - np.sqrt(focal[ix].mean(axis=1))
    lo, hi = np.quantile(boot, [.025, .975])
    for name, value in (('baseline_rmse_pp', base), ('focal_rmse_pp', plan),
                        ('delta_pp', base-plan), ('lo95', lo), ('hi95', hi)):
        close(stat[name], value, f'{key}:{name}')


def method_vector(rows, method, draws):
    arm = sorted((r for r in rows if r['method'] == method), key=lambda r: r['search_draw'])
    ensure([r['search_draw'] for r in arm] == list(range(draws)), f'not one {method} row per trial')
    ensure(all(r['status'] == 'ok' and r['est_d'] is not None and r['target_d'] is not None and
               r['build_calls'] == 0 and r['actual_calls'] <= r['m'] for r in arm),
           f'{method}: incomplete result or mismatched call contract')
    targets = [(r['search_draw'], r['winner'], r['target_a'], r['target_d'], r['gain_count_F']) for r in arm]
    sq = (100 * (np.array([r['est_d'] for r in arm])-np.array([r['target_d'] for r in arm])))**2
    return targets, sq


def read_verify(artifacts, revision):
    source = artifacts / 'methods_synthetic' / 'summary.json'
    summary = load_json(source)
    checks = load_json(artifacts / 'checks/verify-synthetic-proxy.json')
    ensure(checks['exit'] == 0, 'synthetic proxy parity was not approved')
    base = artifacts / 'synthetic'
    out = dict(result_revision=revision, source='artifacts/methods_synthetic/summary.json',
               source_sha256=file_sha(source), regimes={})
    for regime in REGIMES:
        own = load_json(base / f's_proxy_{regime}.json')
        m, n = own['main_audit_m'], own['draws']
        cell = own['cell']
        pl = base / f's_proxy_{regime}.parquet'
        po = base / f's_proxy_oracle_{regime}.parquet'
        for path in (pl, po):
            ensure(file_sha(path) == own['hashes'][path.name] == summary['hashes'][path.name],
                   f'{path}: result hashes do not match')
        ensure(own['hashes'][pl.name] == checks['checks'][regime]['sha256'],
               f'{regime}: raw provenance mismatch with validated data')
        rows = pq.read_table(pl, filters=[('slice', '=', 'matched_m'), ('cache', '=', 'warm'),
                             ('m', '=', m), ('cap_calls', '=', m), ('method', 'in', list(METHODS))]).to_pylist()
        vectors = {method: method_vector(rows, method, n) for method in METHODS}
        identity, focal = vectors['B-PLAN']
        score = {}
        for method, rule in RULES.items():
            targets, baseline = vectors[method]
            ensure(identity == targets, f'{regime}:{method}: frame/W/truth not aligned')
            matched = choose(summary['paired'], regime=regime, cell=cell, slice='matched_m',
                             focal='B-PLAN', baseline=method, focal_cache='warm', baseline_cache='warm',
                             focal_cap_calls=m, baseline_cap_calls=m, focal_m=m, baseline_m=m,
                             n=rows[0]['n'], K=rows[0]['K'], focal_rule='joint', baseline_rule=rule)
            stat = matched['D_F']
            check_delta(stat, baseline, focal, f'{regime}:{method}', n)
            score[METHODS[method]] = stat | dict(comparison_keys={k:v for k,v in matched.items() if not isinstance(v,dict)})
        ours = sorted(pq.read_table(po).to_pylist(), key=lambda r: r['search_draw'])
        ensure([(r['search_draw'], r['winner']) for r in ours] == [(r[0], r[1]) for r in identity],
               f'{regime}: oracle and empirical rosters differ')
        vprop, vor = (1e4*np.array([r[key] for r in ours]) for key in ('var_prop', 'var_oracle'))
        ensure(np.all(vor >= 0) and np.all(vor <= vprop + 1e-12), f'{regime}: variance oracle feasibility')
        oracle = choose(summary['oracle'], regime=regime, cell=cell, m=m)['prop_minus_oracle_pp']
        check_delta(oracle, vprop, vor, f'{regime}:oracle', n)
        score['oracle'] = oracle
        out['regimes'][regime] = dict(n_draws=n, m=m, cell=cell, score=score, sha256=own['hashes'],
                                      search_n=rows[0]['n'], K=rows[0]['K'], N=rows[0]['N'])
    for field in ('m', 'n_draws', 'search_n', 'K', 'N'):
        ensure(len({r[field] for r in out['regimes'].values()}) == 1, f'{field} varies across facets')
    return out


def mark(id_, meta, position, kind, value, lo, hi):
    n = meta['n_draws']
    return dict(id=id_, x=position, y=value, lo=lo, hi=hi, series=kind, slice=meta['cell'],
                unit='independent outer simulation trial', events=None,
                layer='analytic' if kind == 'oracle' else 'observed', display='main',
                uncertainty='mc', method=INTERVAL, planned=n, eligible=n, attempted=n, used=n)


def ledgers(source):
    by_panel = {'proxy.srs': [], 'proxy.proportional': []}
    for j, name in enumerate(REGIMES):
        row = source['regimes'][name]
        for metric in ('paired', 'raw', 'proportional', 'oracle'):
            panel = 'proxy.srs' if metric in ('paired','raw') else 'proxy.proportional'
            pos = j - .17 if metric in ('paired','proportional') else j + .17
            score = row['score'][metric]
            by_panel[panel].append(mark(f'{name}:{metric}', row, pos, metric,
                                        score['delta_pp'], score['lo95'], score['hi95']))
    panels = []
    for key, rows in by_panel.items():
        values = [0, *(x[p] for x in rows for p in ('y', 'lo', 'hi'))]
        if key == 'proxy.srs':
            values.append(.5)  # Practical margin for paired RMSE reduction.
        lo, hi = min(values), max(values)
        pad = (hi - lo) * .09
        panels.append(dict(id=key, marks=rows, axis={
            'x': dict(scale='linear', min=-.55, max=4.55, unit='simulation regime position'),
            'y': dict(scale='linear', min=lo-pad, max=hi+pad, unit='pp'),
        }, visual_orientation='metric on horizontal paper axis'))
    return dict(panels=panels)


def render(source, expected, out):
    # Plot horizontally for regime labels; ledger coordinates are semantic (position, metric).
    f = Figure(figsize=(5.5, 2.75))
    f.text(.287, .866, 'A  Against SRS', weight='bold', fontsize=10)
    f.text(.672, .866, 'B  vs proportional', weight='bold', fontsize=10)
    first = next(iter(source['regimes'].values()))
    f.text(.018, .964, f'Synthetic proxy trials · {first["m"]} winner calls with the same incumbent cache',
           va='top')
    observed = []
    for j, spec in enumerate(expected['panels']):
        raw = j == 0
        ax = f.add_axes([[.287, .29, .330, .535], [.672, .29, .303, .535]][j])
        ax.set_ylim(spec['axis']['x']['max'], spec['axis']['x']['min'])
        ax.set_xlim(spec['axis']['y']['min'], spec['axis']['y']['max'])
        ax.axvline(0, color='#606060', lw=.75, linestyle='--', zorder=1)
        if raw:
            ax.axvline(.5, color='#929292', lw=.85, linestyle=':', zorder=1)
        ax.xaxis.set_major_locator(MultipleLocator(1) if raw else MaxNLocator(3, steps=[1, 2, 2.5, 5, 10]))
        ax.spines[['top', 'left', 'right']].set_visible(False)
        ax.tick_params('y', length=0)
        ax.set_yticks(range(5), list(REGIMES.values()) if raw else ['']*5)
        ax.tick_params('x', length=3, pad=3)
        for y in (0.5, 1.5, 2.5, 3.5):
            ax.axhline(y, color='#eaeaea', lw=.70, zorder=0)
        post = []
        for m in spec['marks']:
            secondary = m['series'] in ('oracle','raw')
            marker = {'oracle':'D','raw':'^'}.get(m['series'],'o')
            ink = '#714019' if secondary else '#125879'
            p, = ax.plot(m['y'], m['x'], marker, ms=4.3, mfc='white' if secondary else ink,
                         mec=ink, mew=.9, zorder=3)
            bar, = ax.plot([m['lo'], m['hi']], [m['x']]*2, color=ink, lw=1.05, zorder=2)
            stat, pos = p.get_data(orig=True)
            ends, _ = bar.get_data(orig=True)
            post.append(m | dict(x=float(pos[0]), y=float(stat[0]), lo=float(ends[0]), hi=float(ends[1])))
        axis = {k: v.copy() for k, v in spec['axis'].items()}
        axis['x'].update(zip(('min', 'max'), reversed(ax.get_ylim())))
        axis['y'].update(zip(('min', 'max'), ax.get_xlim()))
        exclude = {'x', 'y', 'lo', 'hi'}
        observed.append(dict(id=spec['id'], marks=post, axis=axis,
                             caption=[{k: v for k, v in m.items() if k not in exclude} for m in post]))
        ax.set_xlabel('Gain RMSE saved (pp)' if raw else 'Gain error saved (pp)', labelpad=3)
    f.text(.289, .106, '●  SRS with full cache', fontsize=10)
    f.text(.289, .040, '△  SRS with total only', fontsize=10)
    f.text(.672, .106, '●  Planned quotas', fontsize=10)
    f.text(.672, .040, '◇  Oracle headroom', fontsize=10)
    f.savefig(out / f'{STEM}.pdf', metadata={'CreationDate': None, 'ModDate': None})
    return dict(panels=observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--analysis-revision', required=True)
    parser.add_argument('--out', type=Path, required=True)
    a = parser.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    source = read_verify(a.artifacts, a.analysis_revision)
    expected = ledgers(source)
    with mpl.rc_context({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'pdf.fonttype': 42, 'savefig.bbox': None}):
        obs = render(source, expected, a.out)
    for suffix, record in [('source', source), ('expected', expected), ('observed', obs)]:
        (a.out / f'{STEM}.{suffix}.json').write_text(
            json.dumps(record, allow_nan=False, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
