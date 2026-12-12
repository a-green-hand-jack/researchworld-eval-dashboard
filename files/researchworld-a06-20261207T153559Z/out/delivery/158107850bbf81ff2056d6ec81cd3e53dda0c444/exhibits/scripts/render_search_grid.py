#!/usr/bin/env python3
"""Verify and display real search-size sensitivity; keep paired changes in a companion."""

import argparse
import csv
import itertools
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import numpy as np
import pyarrow.parquet as pq
from scipy.stats import t

from prepare_audit_table import file_sha
from prepare_same_winner import DRAWS, SUMMARY, ensure, close, load_json, thresholds


DESIGN = 'R-GRID'
READING = 'pointwise 95% Monte Carlo t intervals over lotteries conditional on fixed real panels'


def verify_interval(source, values, where):
    x = np.asarray(values, dtype=float)
    n = len(x)
    ensure(source['n'] == n, f'{where}: wrong support')
    expect = dict(mean=None, mcse=None, lo95=None, hi95=None)
    if n:
        expect['mean'] = float(x.mean())
    if n > 1:
        s = float(x.std(ddof=1)/np.sqrt(n))
        half = float(t.ppf(.975,n-1))*s
        expect.update(mcse=s, lo95=expect['mean']-half, hi95=expect['mean']+half)
    for k, v in expect.items():
        if v is None:
            ensure(source[k] is None, f'{where}: interval printed without support')
        else:
            close(v, source[k], f'{where}:{k}')
    return expect


def check_paths(summary, cases, ids):
    plan = summary['settings']
    ns, ks, N = plan['ns'], plan['ks'], plan['draws']
    ensure(ns == sorted(set(ns)) and ks == sorted(set(ks)) and ks[0] == 1,
           'grid is not a nested ordered design with incumbent printed separately')
    ensure(sorted(r['search_draw'] for r in ids) == list(range(N)), 'nested search roster mismatch')
    ensure(all(len(r['search_ids']) == len(set(r['search_ids'])) == max(ns) for r in ids),
           'nested search IDs are not unique at the maximum setting')
    keys = set(itertools.product(ns, ks))
    groups = {k:{} for k in keys}
    for r in cases:
        key = r['n'], r['K']
        uid = r['search_draw']
        ensure(key in keys and uid not in groups[key], f'unexpected or duplicate row {key}/{uid}')
        groups[key][uid] = r
    supplied = {(s['n'], s['K']):s for s in summary['cells']}
    ensure(len(supplied) == len(summary['cells']) and supplied.keys() == keys, 'invalid grid summary keys')
    means = {}
    valid_states = ('ok','unresolved_missing')
    for n,K in sorted(keys):
        x = groups[n,K]
        p = supplied[n,K]
        cell = 'R-ONE' if K == 1 else 'R-MAIN' if (n,K) == (plan['main_n'],plan['main_K']) else DESIGN
        ensure(p['cell'] == cell and p['n_draws'] == N and sorted(x) == list(range(N)), f'bad roster for {(n,K)}')
        for r in x.values():
            ensure(r['cell'] == cell and r['status'] in valid_states and (r['E_n'],r['F_n']) == (plan['E'],plan['F']),
                   f'bad case settings for {(n,K)}/{r["search_draw"]}')
            if r['status'] == 'ok':
                thresholds(r)
                if K == 1:
                    ensure(r['winner'] == 0 and r['dS'] == r['dE'] == r['dF'] == 0, 'fixed incumbent gain not zero')
        good = [r for r in x.values() if r['status'] == 'ok']
        used = len(good)
        ensure(p['n_complete'] == used and p['prevalences']['identity']['n'] == used and
               p['prevalences']['identity']['k'] == sum(r['winner'] == 0 for r in good), 'wrong identity support')
        for r in good:
            close(r['d_reuse'], r['dS']-r['dE'], 'reuse contrast')
            close(r['a_reuse'], r['aS']-r['aE'], 'absolute contrast')
        data = {}
        for metric in ('d_reuse','a_reuse','dF','aF'):
            vals = [100*r[metric] for r in good]
            stats = p['mean_pp'][metric]
            data[metric] = dict(source=stats, checked=verify_interval(stats, vals, ((n,K),metric)))
            if used != N:
                lo = 100*float(np.mean([r[metric] if r['status'] == 'ok' else r[metric+'_lo'] for r in x.values()]))
                hi = 100*float(np.mean([r[metric] if r['status'] == 'ok' else r[metric+'_hi'] for r in x.values()]))
                for observed, ref in zip(p['bounds_pp'][metric], [lo,hi], strict=True):
                    close(observed, ref, 'all-draw partial identification range')
        means[n,K] = dict(n=n,K=K,cell=cell,n_draws=N,n_complete=used,bounds_pp=p.get('bounds_pp'),
                          winner_counts=p['winner_counts'], identity=p['prevalences']['identity'], metrics=data)
    source = {(p['n'],p['K'],p['vs_n'],p['vs_K']):p for p in summary['nested_comparisons']}
    ensure(len(source) == len(summary['nested_comparisons']), 'duplicate nested comparison')
    expected = {(n,K,ns[i-1],K) for i,n in enumerate(ns) for K in ks if i}
    expected |= {(n,K,n,ks[j-1]) for n in ns for j,K in enumerate(ks) if j}
    ensure(source.keys() == expected, 'nested comparisons are missing or not adjacent')
    pairs = []
    for (n,K,n0,K0), p in sorted(source.items()):
        a,b = groups[n,K],groups[n0,K0]
        shared = [(a[i],b[i]) for i in range(N) if a[i]['status'] == b[i]['status'] == 'ok']
        nw = sum(x['winner'] != y['winner'] for x,y in shared)
        ensure(p['n_all'] == N and p['winner_switch']['k'] == nw and p['winner_switch']['n'] == len(shared),
               f'wrong nested winner-switch count for {(n,K,n0,K0)}')
        verified = {key:verify_interval(p[key], [100*(x[key]-y[key]) for x,y in shared], ((n,K,n0,K0),key))
                    for key in ('d_reuse','a_reuse','dF','aF')}
        pairs.append(dict(source=p, checked=verified, verifiedswitch=nw))
    return means, pairs


def record(table, row, key, unit, n, N, value, check, digits=2, missing='—'):
    status = 'observed' if value is not None else 'undefined'
    where = dict(table=table, row=row, column=key, unit=unit, used=n, planned=N, status=status, digits=digits)
    formatted = f'{value:.{digits}f}' if value is not None else ''
    if formatted.startswith('-') and not float(formatted):
        formatted = formatted[1:]
    printed = formatted if formatted else missing
    if formatted and not float(formatted) and value != 0:
        printed = '≈0'
    actual = where | dict(value=formatted, printed=printed)
    return where | {'value':check}, actual


def main_grid(plan, means, out, test_view):
    ns, ks = plan['ns'], plan['ks'][1:]  # Fixed incumbent control is in source records, not a separate search bank line.
    N = plan['draws']
    width, height = 2.75, 2.21
    f = Figure(figsize=(width,height))
    f.text(.045,.916,'Reuse optimism on MMLU-Pro' if not test_view else 'Non-study grid fixture',fontsize=11,weight='bold')
    ax = f.add_axes([.186,.178,.777,.535])
    ax.set_xlim(0,len(ks)); ax.set_ylim(len(ns),0)
    ax.set_xticks(np.arange(len(ks))+.5, ks); ax.xaxis.tick_top()
    ax.set_yticks(np.arange(len(ns))+.5, ns)
    ax.tick_params(length=0,pad=2)
    ax.spines[:].set_visible(False)
    f.text(.57,.827,'Candidate prompts',ha='center')
    f.text(.042,.442,'Search questions',rotation=90,ha='center',va='center')
    lohi = max([abs(means[n,K]['metrics']['d_reuse']['source']['mean']) for n in ns for K in ks
                if means[n,K]['n_complete'] == N] or [1]) or 1
    incomplete = 0
    expected, observed = [], []
    for i,n in enumerate(ns):
        for j,K in enumerate(ks):
            part = means[n,K]
            metric = part['metrics']['d_reuse']
            complete = part['n_complete'] == N
            src, ref = (metric['source']['mean'],metric['checked']['mean']) if complete else (None,None)
            e,a = record('search_grid',f'{n}/{K}','reuse','pp',N if complete else 0,N,src,ref,digits=1)
            incomplete += int(not complete)
            if complete:
                # Exact printed numeric labels are the quantitative encoding; hue/tint is redundant.
                shade = mpl.colormaps['Blues' if src >= 0 else 'Oranges'](.10 + .20*abs(src)/lohi)
                if src == 0: shade = '#f6f6f6'
            else:
                shade = '#eeeeee'
            primary = (n,K) == (plan['main_n'],plan['main_K'])
            ax.add_patch(Rectangle((j+.025,i+.027),.95,.946,facecolor=shade,
                                   ec='black' if primary else 'none',lw=1.25))
            artist = ax.text(j+.5,i+.5,a['printed'],ha='center',va='center',weight='bold' if primary else 'normal')
            expected.append(e); observed.append(a | {'printed':artist.get_text()})
    f.text(.5,.090,'Mean search minus reservoir gain (pp)',ha='center')
    if incomplete:
        f.text(.5,.018,'— incomplete all-draw scores',ha='center')
    f.savefig(out/'search_grid.pdf',metadata={'CreationDate':None,'ModDate':None})
    return expected, observed


def paired_table(pairs, out):
    expected, observed = [], []
    for factor in ('questions','prompts'):
        tex = [r'\begingroup', r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.09}',
               r'\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}lrrr@{}}', r'\toprule',
               (r'$K$ & Added questions' if factor == 'questions' else r'$n$ & Added candidates') +
               r' & Paired replays & Switched & $\Delta$ reuse (pp) [95\% CI] \\',r'\midrule']
        rows = [r for r in pairs if (r['source']['n'] != r['source']['vs_n']) == (factor == 'questions')]
        col, alter = ('K','n') if factor == 'questions' else ('n','K')
        rows.sort(key=lambda p:(p['source'][col],p['source'][alter]))
        previous = None
        for r in rows:
            p, x = r['source'], r['checked']['d_reuse']
            s = p['d_reuse']
            n = s['n']
            key = f'{p[col]}/{p["vs_"+alter]}:{p[alter]}'
            base = ['' if p[col] == previous else str(p[col]), f'{p["vs_"+alter]} $\\to$ {p[alter]}']
            cells = {}
            for field, unit, src, ref, digits in [('paired','lotteries',n,p['winner_switch']['n'],0),
                                                  ('switch','lotteries',p['winner_switch']['k'],r['verifiedswitch'],0)] + [
                    (f, 'pp', s[f], x[f], 2) for f in ('mean','lo95','hi95')]:
                e,a = record(f'search_paired_{factor}',key,field,unit,n,p['n_all'],src,ref,digits)
                if field != 'paired' and not n:
                    e.update(status='undefined',value=None)
                    a.update(status='undefined',value='',printed='—')
                if unit == 'pp':
                    if a['printed'] == '≈0':
                        a['printed'] = r'$\approx0$'
                    elif a['printed'] == '—':
                        a['printed'] = r'\textemdash{}'
                    else:
                        a['printed'] = '$' + a['printed'] + '$'
                expected.append(e); observed.append(a)
                cells[field] = a['printed']
            effect = cells['mean']
            if n > 1:
                effect += f' [{cells["lo95"]}, {cells["hi95"]}]'
            tex.append(' & '.join(base + [cells['paired'],cells['switch'].replace('—',r'\textemdash{}'),effect]) + r' \\')
            previous = p[col]
        tex.extend([r'\bottomrule',r'\end{tabular*}',r'\endgroup'])
        (out/f'search_paired_{factor}.tex').write_text('\n'.join(tex)+'\n')
    return expected, observed


def context_table(summary, out):
    plan = summary['settings']
    Kmax = max(plan['ks'])
    pool = {row['candidate']:row for row in summary['candidates']}
    ensure(len(pool) == len(summary['candidates']) and set(pool) == set(range(Kmax)), 'candidate roster mismatch')
    tex = [r'\begingroup', r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.09}',
           r'\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}rrrr@{}}', r'\toprule',
           r'& \multicolumn{2}{c}{Accuracy range (pp)} & \multicolumn{2}{c}{Mean disagreement (\%)} \\',
           r'\cmidrule(lr){2-3}\cmidrule(l){4-5}', r'Candidates & Reservoir & Fresh & Reservoir & Fresh \\', r'\midrule']
    expected, observed, context = [], [], []
    counts, matrices = {}, {}
    for frame in ('E','F'):
        N = plan[frame]
        counts[frame] = [pool[j][frame] for j in range(Kmax)]
        ensure(all(len(c) == 2 and all(type(v) is int for v in c) and 0 <= c[0] <= c[1] <= N
                   for c in counts[frame]), f'{frame}: invalid accuracy count range')
        if frame in summary['dependence']:
            matrix = np.asarray(summary['dependence'][frame]['disagreement'],dtype=float)
            ensure(matrix.shape == (Kmax,Kmax) and np.all((matrix >= 0) & (matrix <= 1)) and
                   np.array_equal(matrix,matrix.T) and np.all(matrix.diagonal() == 0),
                   f'{frame}: invalid paired disagreement matrix')
            for j in range(Kmax):
                close(matrix[0,j]*N,pool[j][frame+'_incumbent_discordant'],f'{frame}: incumbent discordance')
            matrices[frame] = matrix
    for K in plan['ks']:
        parts, ctx = [], {'K':K}
        for measure in ('accuracy_range','disagreement'):
            for frame in ('E','F'):
                if measure == 'accuracy_range':
                    xs = counts[frame][:K]
                    N = K
                    n = sum(lo == hi for lo,hi in xs)
                    value = (max(lo for lo,_ in xs)-min(lo for lo,_ in xs))*100/plan[frame] if n == N else None
                    independent = 100*np.ptp([x[0]/plan[frame] for x in xs]) if value is not None else None
                    unit = 'pp'
                else:
                    N = K*(K-1)//2
                    n = N if frame in matrices else 0
                    matrix = matrices.get(frame)
                    value = 100*float(np.mean(matrix[:K,:K][np.triu_indices(K,k=1)])) if n else None
                    independent = (100*sum(matrix[i,j] for i,j in itertools.combinations(range(K),2))/N
                                   if n else None)
                    unit = '%'
                key = f'{measure}_{frame}'
                ctx[key] = {'value':value,'unit':unit,'planned':N,'used':n}
                e,a = record('search_grid_context',str(K),key,unit,n,N,value,independent)
                expected.append(e); observed.append(a)
                parts.append(a['printed'].replace('—',r'\textemdash{}').replace('≈',r'$\approx$'))
        context.append(ctx)
        tex.append(' & '.join([str(K),*parts]) + r' \\')
    tex.extend([r'\bottomrule',r'\end{tabular*}',r'\endgroup'])
    (out/'search_grid_context.tex').write_text('\n'.join(tex)+'\n')
    return expected, observed, context


def ledgers(out, stem, expected, observed):
    for state, data in [('expected',expected),('observed',observed)]:
        for digits in sorted({c['digits'] for c in data}):
            subset = [c for c in data if c['digits'] == digits]
            with (out/f'{stem}.{state}.{digits}.csv').open('w',newline='') as handle:
                writer = csv.DictWriter(handle,fieldnames=list(subset[0]))
                writer.writeheader(); writer.writerows(subset)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gap-dir', type=Path, required=True)
    p.add_argument('--analysis-revision', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--test-fixture',action='store_true')
    a = p.parse_args()
    data = a.gap_dir
    summary = load_json(data/SUMMARY)
    ensure((summary['source'] == 'FIXTURE-ONLY') == a.test_fixture, 'fixture flag and source must agree')
    plan = summary['settings']
    means, pairs = check_paths(summary,pq.read_table(data/DRAWS).to_pylist(),
                               pq.read_table(data/'search_ids.parquet').to_pylist())
    a.out.mkdir(parents=True,exist_ok=True)
    with mpl.rc_context({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'savefig.bbox':None}):
        ledgers(a.out,'search_grid',*main_grid(plan,means,a.out,a.test_fixture))
    ledgers(a.out,'search_paired',*paired_table(pairs,a.out))
    truth_expected, truth_observed, context = context_table(summary,a.out)
    ledgers(a.out,'search_grid_context',truth_expected,truth_observed)
    source = dict(result_revision=a.analysis_revision, fingerprint=summary['source'], plan=plan,
                  interval=READING, candidates=summary['candidates'], dependence=summary['dependence'], context=context,
                  settings=list(means.values()), pairs=[r['source'] for r in pairs],
                  sha256={v:file_sha(data/v) for v in (SUMMARY,DRAWS,'search_ids.parquet')})
    (a.out/'search_grid.source.json').write_text(json.dumps(source,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
