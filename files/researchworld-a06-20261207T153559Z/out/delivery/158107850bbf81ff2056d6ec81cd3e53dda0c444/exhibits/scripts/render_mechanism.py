#!/usr/bin/env python3
"""Plot predeclared matched synthetic search controls at n=64, K=16."""

import argparse
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
import numpy as np
import pyarrow.parquet as pq
from scipy.stats import hypergeom, t

from prepare_audit_table import file_sha
from prepare_same_winner import close, ensure, load_json
from render_proxy import choose


PAIRS = (('exact_independent', 'exact_duplicate', 'Copied\ncolumns'),
         ('rho0', 'rho90', 'Coupled\nerrors'), ('near_tie', 'clear_best', 'Clear\nwinner'))
POINTWISE = '95% pointwise paired t interval over independent simulation trials'


def checked_data(base, rev):
    source_name = 's_mechanism_summary.json'
    raw_name = 's_mechanism_draws.parquet'
    context_name = 's_mechanism_dependence.parquet'
    summary = load_json(base / source_name)
    ensure(summary['fingerprint_pass'], 'synthetic fingerprint did not pass')
    for key in (raw_name, context_name):
        ensure(file_sha(base / key) == summary['hashes'][key], f'provenance mismatch: {key}')
    plan = summary['plan']
    n, K, N = 64, 16, plan['draws']
    keys = [x for pair in PAIRS for x in pair[:2]]
    rows = pq.read_table(base / raw_name, filters=[('n', '=', n), ('K', '=', K),
                         ('regime', 'in', keys)], columns=['regime','search_draw','status','d_reuse']).to_pylist()
    context = pq.read_table(base / context_name, filters=[('regime', 'in', keys)]).to_pylist()
    d_reuse, dependence = {}, {}
    for key in keys:
        obs, dep = [sorted((r for r in rr if r['regime'] == key), key=lambda r:r['search_draw'])
                    for rr in (rows, context)]
        ensure([r['search_draw'] for r in obs] == [r['search_draw'] for r in dep] == list(range(N)),
               f'{key}: mismatched synthetic roster')
        ensure(all(r['status'] == 'ok' for r in obs), f'{key}: incomplete draw status')
        d_reuse[key] = 100*np.array([r['d_reuse'] for r in obs])
        value = summary['rho_measured'][key]
        for frame in ('rho_E','rho_F'):
            close(float(np.mean([r[frame] for r in dep])), value[frame]['mean'], f'{key}:{frame}')
        dependence[key] = value
    equal = [r for r in context if r['regime'].startswith('exact_')]
    M = plan['E']//4
    ensure(all(r['E_min'] == r['E_max'] == M for r in equal), 'unequal exact reservoir margins')
    ensure(not np.any(d_reuse['exact_duplicate']), 'copied columns produce a gain')
    # Expected maximum search successes under independent fixed-margin columns.
    cdf = hypergeom.cdf(np.arange(n), plan['E'], M, n)
    fingerprint_pp = 100*((1-cdf**K).sum()/n-M/plan['E'])
    close(fingerprint_pp, summary['analytic_fingerprint_pp'], 'exact-margin analytic fingerprint')
    stats = []
    for a, b, _ in PAIRS:
        exact = choose(summary['paired_changed_factor'], a=a, b=b, n=n, K=K)['d_reuse_diff_pp']
        x = d_reuse[a] - d_reuse[b]
        mu, mcse = float(x.mean()), float(x.std(ddof=1)/np.sqrt(N))
        ensure(exact['n'] == N, f'{a}–{b}: wrong paired support')
        q = float(t.ppf(.975, N-1))
        for key, val in [('mean', mu), ('mcse', mcse), ('lo95', mu-q*mcse), ('hi95', mu+q*mcse)]:
            close(val, exact[key], f'{a}–{b}:{key}')
        stats.append(dict(lhs=a, rhs=b, contrast=exact))
    return dict(result_revision=rev, summary_file=source_name, summary_sha256=file_sha(base/source_name),
                case_sha256={k:summary['hashes'][k] for k in (raw_name, context_name)},
                settings=dict(n=n,K=K,draws=N,E=plan['E'],F=plan['F'],seed=plan['seed_mechanism']),
                contrasts=stats, rho_measured=dependence, analytic_fingerprint_pp=summary['analytic_fingerprint_pp'])


def expected_panel(source):
    trials = source['settings']['draws']
    support = dict(slice='synthetic mechanism n=64 K=16', planned=trials, eligible=trials,
                   attempted=trials, used=trials, unit='independent outer simulation trial',
                   events=None, display='main')
    marks = []
    for j, r in enumerate(source['contrasts']):
        c = r['contrast']
        x = -.12 if j == 0 else j
        marks.append(dict(id=r['lhs']+'-'+r['rhs'], x=x, y=c['mean'], lo=c['lo95'], hi=c['hi95'],
                          series='paired effect', layer='observed', uncertainty='mc', method=POINTWISE, **support))
    marks.append(dict(id='analytic-independent-minus-copied', x=.12, y=source['analytic_fingerprint_pp'],
                      lo=None, hi=None, series='analytic check', layer='analytic', uncertainty='none', method='none',
                      **(support | {k:0 for k in ('planned','eligible','attempted','used')})))
    lo = min(0, *(m['lo'] if m['lo'] is not None else m['y'] for m in marks))
    hi = max(0, *(m['hi'] if m['hi'] is not None else m['y'] for m in marks))
    scale = dict(x=dict(unit='factor position', scale='linear', min=-.55, max=2.55),
                 y=dict(unit='pp', scale='linear', min=lo-.06*(hi-lo), max=hi+.12*(hi-lo)))
    return dict(id='paired.synthetic_mechanism', axis=scale, marks=marks)


def plot(expected, out):
    f = Figure(figsize=(2.75, 2.21))
    f.text(.045, .916, 'Reuse optimism in simulation', weight='bold', fontsize=11)
    ax = f.add_axes([.228,.33,.734,.48])
    ax.set_xticks([0, 1, 2], [s[2] for s in PAIRS])
    ax.set_xlim(expected['axis']['x']['min'], expected['axis']['x']['max'])
    ax.set_ylim(expected['axis']['y']['min'], expected['axis']['y']['max'])
    ax.set_ylabel('Reduction (pp)', labelpad=3)
    ax.spines[['right','top']].set_visible(False)
    ax.tick_params('x', length=0, pad=4)
    ax.tick_params('y', length=3, pad=3)
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.axhline(0, color='#707070', linestyle='--', lw=.75)
    observed = []
    for row in expected['marks']:
        x, y = row['x'], row['y']
        empirical = row['series']=='paired effect'
        p, = ax.plot(x, y, 'o' if empirical else 'D', ms=3.5 if empirical else 4.7,
                     mfc='#125879' if empirical else 'white',
                     mec='#125879' if empirical else '#754921', mew=.9, zorder=3)
        lo = hi = None
        if empirical:
            v, = ax.plot([x, x], [row['lo'], row['hi']], color='#262626', lw=1.1, zorder=2)
            for end in (row['lo'], row['hi']):
                ax.plot([x-.07, x+.07], [end,end], color='#262626', lw=.9)
            _, observed_ends = v.get_data(orig=True)
            lo, hi = map(float, observed_ends)
        ox, oy = p.get_data(orig=True)
        observed.append(row | dict(x=float(ox[0]), y=float(oy[0]), lo=lo, hi=hi))
    f.text(.515,.063, '●  Paired     ◇  Analytic check', ha='center')
    f.savefig(out / 'mechanism_controls.pdf', metadata={'CreationDate':None,'ModDate':None})
    axes = {k: expected['axis'][k] | dict(zip(('min','max'), lim))
            for k, lim in [('x',ax.get_xlim()),('y',ax.get_ylim())]}
    return expected | dict(axis=axes, marks=observed, caption=[
        {k:v for k,v in m.items() if k not in ('x','y','lo','hi')} for m in observed])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--synthetic', type=Path, required=True)
    p.add_argument('--analysis-revision', required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    source = checked_data(a.synthetic, a.analysis_revision)
    expected = expected_panel(source)
    with mpl.rc_context({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'savefig.bbox':None}):
        observed = plot(expected, a.out)
    for key, data in [('source',source),('expected',{'panels':[expected]}),('observed',{'panels':[observed]})]:
        (a.out/f'mechanism_controls.{key}.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
