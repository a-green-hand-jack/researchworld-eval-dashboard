"""Paired fixed-field census for published multi-task score panels."""
import argparse
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction as F
import gzip
import io
import json
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from .frontier import (aggregate, capped, compare, inverse, needed, check_boundary, replay)
from .sources import dump, hf, helm, verify
from .validate import brute_even_scores, check_even_frontier

RULES = ('mean','median')
CAPS = tuple(F(c,100) for c in (2,5,10,20))
MARGIN = F(1,1000)
ENDPOINTS = ('margin','sole','shared_or_better')
CLASSES = ('mean_only','median_only','reversal','equal_nonempty','both_empty','unknown')
PAIR = ('neither','mean_only','median_only','both','unknown')


def q(f):
    return None if f is None else str(f)


def fnum(f):
    return None if f is None else float(f)


@contextmanager
def jsonl_writer(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_name(path.name+'.partial')
    with tmp.open('wb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as archive:
        with io.TextIOWrapper(archive,encoding='utf-8',newline='\n') as text:
            yield lambda row: text.write(json.dumps(row,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n')
    tmp.replace(path)


def read_jsonl(path, key='id'):
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        rows = [json.loads(line) for line in fh]
    if key is None:
        return rows
    result = {r[key]:r for r in rows}
    assert len(rows)==len(result)
    return result


def baseline(panel, rules=RULES, weights=None):
    agg = {r: {k:aggregate(x,r,weights if r=='mean' else None) for k,x in panel.rows.items()} for r in rules}
    leaders = {r:max(vals.values()) for r,vals in agg.items()}
    leader_ids = {r:[k for k,v in vals.items() if v==leaders[r]] for r,vals in agg.items()}
    return agg, leaders, leader_ids


def competition(values):
    rank = {}
    for i,x in enumerate(sorted(values.values(),reverse=True),1):
        rank.setdefault(x,i)
    return {k:rank[v] for k,v in values.items()}


def paired(agg, leaders):
    return {k for k in agg['mean'] if all(values[k]<leaders[r] for r,values in agg.items())}


def widths(m):
    return sorted({1,ceil(m/10),ceil(m/4),ceil(m/2),m})


def booleans(a,b):
    return PAIR[int(a)+2*int(b)]


def has(k,w):
    return w is not None and k>=w


def per_case(x, leaders, margin, *, mode='absolute', weights=None, check=False):
    thresholds = {r:v+margin for r,v in leaders.items()}
    fs = {r:inverse(x,thresholds[r],r,mode,weights if r=='mean' else None) for r in RULES}
    if check:
        for r in RULES:
            check_boundary(x,thresholds[r],r,fs[r],mode,weights if r=='mean' else None)
        if len(x) <= 8 and len(x)%2==0:
            check_even_frontier(x,thresholds['median'],fs['median'],mode)
    category, directions = compare(*[fs[r] for r in RULES])
    cut = []
    for c in CAPS:
        cut.append(fixed(x, c, leaders, margin, mode=mode, weights=weights, fs=fs, check=check))
    return fs,category,directions,cut


def fixed(x, c, leaders, margin, *, mode='absolute', weights=None, fs=None, check=False):
    y = capped(x,c,mode)
    record = dict(cap_pp=float(c*100), cap_exact=q(c))
    brute = brute_even_scores(x,c,mode) if check and len(x)%2==0 and len(x)<=8 else None
    for endpoint in ENDPOINTS:
        strict = endpoint=='sole'
        record[endpoint] = {}
        for r in RULES:
            t = leaders[r]+(margin if endpoint=='margin' else 0)
            w = weights if r=='mean' else None
            n,idx = needed(x,y,t,r,strict,w)
            if check and n is not None:
                assert len(idx)==n
                v = replay(x,y,idx,r,w)
                assert (v>t if strict else v>=t)
            if brute is not None and r=='median':
                d,s = brute
                good = lambda v: v>2*t*d if strict else v>=2*t*d
                assert n==next((k for k,u in enumerate(s) if good(u[0])),None)
            if endpoint=='margin' and fs is not None:
                assert n==next((k for k,v in enumerate(fs[r]) if v is not None and v<=c),None)
            record[endpoint][r] = dict(min_k=n, witness_task_indices=idx)
    return record


def pack_directions(directions):
    return {r: dict(max_width_pp=fnum(d['max_width']*100 if d['max_width'] is not None else None),
                    max_width_exact=q(d['max_width']),max_width_k=d['max_width_k'],
                    thin=d['thin'],singleton_only=d['singleton_only'],has_singleton=d['has_singleton'],
                    intervals=[dict(k=k,lo=q(a),hi=q(b) if b is not None else '1',hi_included=b is None)
                               for k,a,b in d['intervals']]) for r,d in directions.items()}


def summarize(cases, m, cohort):
    n = len(cases)
    categories = Counter(r['class'] for r in cases)
    direction = {}
    for side in RULES:
        dirs = [r['directions'][side] for r in cases if r['directions'][side]['max_width_exact'] is not None]
        vals = [F(d['max_width_exact'])*100 for d in dirs]
        direction[side] = dict(n=len(dirs), thin_n=sum(d['thin'] for d in dirs),
                               has_singleton_n=sum(d['has_singleton'] for d in dirs),
                               singleton_only_n=sum(d['singleton_only'] for d in dirs),
                               min_max_width_pp=fnum(min(vals, default=None)),
                               median_max_width_pp=fnum(median(vals) if vals else None),
                               max_max_width_pp=fnum(max(vals, default=None)))
    grid = []
    for j,c in enumerate(CAPS):
        for k in widths(m):
            for end in ENDPOINTS:
                ct = Counter(booleans(*(has(k,r['cuts'][j][end][a]['min_k']) for a in RULES)) for r in cases)
                ties = {a:sum(has(k,r['cuts'][j]['shared_or_better'][a]['min_k']) and
                              not has(k,r['cuts'][j]['sole'][a]['min_k']) for r in cases) for a in RULES}
                assert sum(ct.values())==n
                grid.append(dict(k=k,cap_pp=float(c*100),cap_exact=q(c),endpoint=end,n=n,
                                 counts={v:ct[v] for v in PAIR},exact_ties_from_optimal_score=ties))
    return dict(cohort=cohort,n=n,categories={v:categories[v] for v in CLASSES},direction=direction,
                global_empty={a:sum(r['ceiling'][a] for r in cases) for a in RULES},
                global_ceiling_equal={a:sum(r['ceiling_equal'][a] for r in cases) for a in RULES},grid=grid)


def study(panel,out,limit=None):
    then = perf_counter()
    agg, leader, ids = baseline(panel)
    ranks = competition(agg['mean'])
    n = len(ranks)
    m = len(panel.tasks)
    cutoff = ceil(n/10)
    targets = paired(agg,leader)
    near = {k for k in targets if ranks[k]<=cutoff}
    keys = sorted(targets) if limit is None else sorted(targets)[:limit]
    assert keys and len(near) <= len(targets) <= n
    max_err = max(abs(panel.native[k]-agg['mean'][k]) for k in panel.native)
    if max_err>F(1,10**12):
        raise ValueError(f'{panel.name} official-score replay failed: {max_err}')
    roster_path = out / f'{panel.name}-roster.jsonl.gz'
    with jsonl_writer(roster_path) as add:
        for k in panel.rows:
            add(dict(id=k,panel=panel.name,**panel.metadata[k],pair_target=k in targets,near_top=k in near,
                     baseline_mean_rank=ranks[k],rank_cutoff=cutoff,
                     aggregates={r:q(agg[r][k]) for r in RULES},native=q(panel.native.get(k))))
    cases = []
    with jsonl_writer(out / f'{panel.name}-cases.jsonl.gz') as add:
        for k in keys:
            x = panel.rows[k]
            fs, category, directions, cut = per_case(x,leader,MARGIN,check=True)
            row = dict(id=k,panel=panel.name,baseline_mean_rank=ranks[k],near_top=k in near,class_=category,
                       fronts={r:[q(c) for c in fs[r]] for r in RULES},directions=pack_directions(directions),
                       gap={r:q(leader[r]-agg[r][k]) for r in RULES},
                       ceiling={r:leader[r]+MARGIN>1 for r in RULES},
                       ceiling_equal={r:leader[r]+MARGIN==1 for r in RULES},
                       status='exact',cuts=cut)
            row['class']=row.pop('class_')
            cases.append(row)
            add(row)
    pair_source = 'all common nonleaders' if limit is None else 'development smoke subset (not census)'
    subsets = [summarize(cases,m,'full'),summarize([r for r in cases if r['near_top']],m,'near_top')]
    assert len(cases)==len(keys) and (limit is not None or subsets[1]['n']==len(near))
    summary = dict(panel=panel.name,m=m,tasks=panel.tasks,eligible_n=n,paired_n=len(targets),near_top_n=len(near),
                   data_flow=dict(panel.flow),excluded=panel.auxiliary['excluded'],
                   near_top_rank_cutoff=cutoff,near_top_full_roster_n=sum(v<=cutoff for v in ranks.values()),
                   max_native_replay_error_pp=float(max_err*100),native_replayed_n=len(panel.native),
                   score_precision='exact JSON decimal lexemes' if panel.name=='helm' else 'exact Parquet IEEE-754 float64 values, adjusted scores divided by 100 as rationals',
                   margin_pp=float(MARGIN*100),cap_unit='absolute task-score percentage points',
                   solver_status='exact rational/integer; no numerical tolerance or unknowns',
                   validation=dict(witness_replay='every computed distinct frontier boundary and fixed endpoint',
                                   exhaustive_median_case_n=len(keys) if m<=8 and m%2==0 else 0,
                                   exhaustive_median='all masks at each fixed cap, boundaries and exact left limits' if m<=8 and m%2==0 else None),
                   pair_source=pair_source,cut_widths=widths(m),cut_caps_pp=[float(c*100) for c in CAPS],
                   leaders={r:dict(ids=ids[r],score_exact=q(leader[r]),score_pp=float(leader[r]*100)) for r in RULES},
                   subsets=subsets)
    dump(out / f'{panel.name}-summary.json',summary)
    print(f'{panel.name}: {n} eligible; {len(keys)} processed; {len(near)} near-top; {perf_counter()-then:.2f} elapsed seconds',flush=True)
    return summary


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--panel',choices=['helm','hf','both'],default='both')
    ap.add_argument('--smoke',type=int,help='development only: first N paired keys')
    args = ap.parse_args()
    verify(args.cache)
    for load in ({'helm':[helm],'hf':[hf],'both':[helm,hf]}[args.panel]):
        study(load(args.cache),args.out,args.smoke)
