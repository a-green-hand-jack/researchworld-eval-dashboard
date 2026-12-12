#!/usr/bin/env python3
"""Appendix arithmetic for the real headline and its fixed-incumbent control."""

import argparse
from pathlib import Path
from collections import Counter
import json

import pyarrow.parquet as pq

from prepare_audit_table import file_sha
from prepare_same_winner import DRAWS, SUMMARY, load_json, ensure, verify_moment, thresholds
from render_search_grid import ledgers, record, verify_interval
from render_proxy import choose

STEM = 'same_winner_scores'
SCORES = (('S','Search score ($S$)'),('E','Reservoir score ($E$)'),('F','Fresh score ($F$)'),
          ('_reuse','Reuse, $S-E$'),('_transfer','Frame gap, $E-F$'),('_total','Total, $S-F$'))


def render(gap_dir, out, revision):
    summary = load_json(gap_dir/SUMMARY)
    lock = summary['settings']
    N, n, K = lock['draws'], lock['main_n'], lock['main_K']
    rows = pq.read_table(gap_dir/DRAWS,filters=[('n','=',n),('K','in',[1,K])]).to_pylist()
    tex = [r'\begingroup', r'\setlength{\tabcolsep}{5pt}', r'\renewcommand{\arraystretch}{1.1}',
           r'\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}rr@{}}', r'\toprule',
           r'& \multicolumn{2}{c}{Mean [95\% Monte Carlo interval]} \\',r'\cmidrule(l){2-3}',
           r'Quantity & Absolute accuracy & Gain over incumbent \\']
    expected, observed, data = [], [], {}
    for width, cell, label in [(K,'R-MAIN',f'Selected winner ($K={K}$)'),(1,'R-ONE','Fixed incumbent ($K=1$)')]:
        source = choose(summary['cells'], n=n,K=width,cell=cell)
        arm = sorted((r for r in rows if r['cell'] == cell and r['K'] == width),key=lambda r:r['search_draw'])
        ensure([r['search_draw'] for r in arm] == list(range(N)) and source['n_draws'] == N, f'{cell}: wrong draw roster')
        ensure(all(r['status'] == 'ok' for r in arm) and source['n_complete'] == N,
               f'{cell}: use complete-cases and add an explicit bound table if outcomes are missing')
        paths = Counter(thresholds(r) for r in arm)
        ensure(paths == Counter(source['point_3way_SEF_all_draws']), f'{cell}: decision path mismatch')
        prevalences = source['prevalences']
        counts = {'identity':sum(r['winner']==0 for r in arm),
                  'strict_positive_to_negative':sum(r['count_dS']>0 and r['count_dF']<0 for r in arm),
                  'strict_negative_to_positive':sum(r['count_dS']<0 and r['count_dF']>0 for r in arm),
                  'apparent_zero':sum(r['count_dS']==0 for r in arm), 'true_zero':sum(r['count_dF']==0 for r in arm),
                  'apparent_promotion':sum(r['point_S'] for r in arm),'true_actionable':sum(r['point_F'] for r in arm)}
        for metric,k in counts.items():
            ensure((k,N) == (prevalences[metric]['k'],prevalences[metric]['n']), f'{cell}: {metric} mismatch')
        if width == 1:
            ensure(counts['identity'] == N and paths == {'000':N}, 'invalid incumbent control')
        data[cell] = dict(n=n,K=width,draws=N,scores=source['mean_pp'], paths=dict(paths), prevalences=prevalences)
        tex += [r'\midrule',rf'\multicolumn{{3}}{{@{{}}l}}{{\textit{{{label}}}}} \\']
        for idx,(key,title) in enumerate(SCORES):
            bits = [title]
            for y in ('a','d'):
                metric = y+key
                stat = source['mean_pp'][metric]
                if idx<3:
                    val = [100*r[metric] for r in arm]
                else:
                    l,h = ('SE','EF','SF')[idx-3]
                    val = [100*(r[y+l]-r[y+h]) for r in arm]
                verify_moment(stat,val,metric)
                reference = verify_interval(stat,val,metric)
                values = []
                unit = '%' if y == 'a' and idx < 3 else 'pp'
                for field in ('mean','lo95','hi95'):
                    v = stat[field]
                    e,a = record(STEM,f'{cell}/{key}',f'{y}/{field}',unit,N,N,v,reference[field],digits=3)
                    display = a['printed'] if a['printed'] != '≈0' else r'\approx 0'
                    a['printed'] = f'${display}$'
                    expected.append(e); observed.append(a); values.append(a['printed'])
                bits.append(f'{values[0]} [{values[1]}, {values[2]}]')
            tex.append(' & '.join(bits)+r' \\')
    tex += [r'\bottomrule',r'\end{tabular*}',r'\endgroup']
    out.mkdir(parents=True,exist_ok=True)
    ledgers(out,STEM,expected,observed)
    (out/f'{STEM}.tex').write_text('\n'.join(tex)+'\n')
    (out/f'{STEM}.source.json').write_text(json.dumps(dict(result_revision=revision, data=data,
        sha256={p:file_sha(gap_dir/p) for p in (DRAWS,SUMMARY)}),indent=2,allow_nan=False)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gap-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--analysis-revision',required=True)
    a = p.parse_args()
    render(a.gap_dir,a.out,a.analysis_revision)


if __name__ == '__main__':
    main()
