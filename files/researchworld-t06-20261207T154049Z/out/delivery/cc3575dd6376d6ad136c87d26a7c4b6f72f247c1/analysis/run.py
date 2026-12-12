"""Run the frozen outcome-edit audit; raw sources stay local, results are keyed."""
import os
for _var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_var] = '1'

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import platform
import resource
from time import perf_counter
import traceback

import numpy as np
import pandas as pd
import pyarrow
import scipy

from boards import PRIMARY, MT, digest, load
from bt import Board
from certificate import Pair
from adjudicate import budget_decision,radius,mt_difference,next_mt_query,overtake_candidates
from oracle import audit
from simulate import uniform_draw,uniform_summary,Bootstrap,bootstrap_summary

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE/'plan.json').read_text())
assert tuple(PLAN['primary'])==PRIMARY
SOURCE_NAMES = ['adjudicate.py','boards.py','bt.py','certificate.py','fetch_data.py','inputs.json',
                'oracle.py','plan.json','run.py','simulate.py']
PINS = None
PANELS = None
ENV = dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
           scipy=scipy.__version__,pyarrow=pyarrow.__version__,system=platform.system(),
           machine=platform.machine(),threads_per_worker=1)


def from_numpy(obj):
    if isinstance(obj,np.generic):
        return obj.item()
    raise TypeError(f'Unexpected JSON field type {type(obj)}')


def json_bytes(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,default=from_numpy)+'\n').encode()


def put(path,contents):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_name(f'{path.name}.pid{os.getpid()}.partial')
    tmp.write_bytes(contents)
    tmp.replace(path)


def write(path,obj):
    put(path,json_bytes(obj))


def write_rows(path,rows):
    put(path,gzip.compress(b''.join(map(json_bytes,rows)),mtime=0))


def read_rows(path):
    with gzip.open(path,'rb') as f:
        return [json.loads(x) for x in f]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def initial_grid(N):
    out = {i:['zero' if i==0 else 'one_edit'] for i in PLAN['special_counts'] if i<=N}
    for a,b in PLAN['grid_denominators']:
        out.setdefault(N*a//b,[]).append(f'{a}/{b}')
    return dict(sorted(out.items()))


def manifest(B):
    p = B.panel
    groups = {r.group for r in B.rows}
    d = B.design
    degree = np.bincount(d.a,weights=B.n,minlength=len(B.ids))+np.bincount(d.b,weights=B.n,minlength=len(B.ids))
    return dict(board=p.name, family=p.family, ridge=d.ridge, eligible_N=B.N, entrants=len(p.roster),
                roster=list(B.ids), roster_degrees={i:int(n) for i,n in zip(B.ids,degree,strict=True)},
                scheduled_edges=len(B.edges), ties=int(B.caps[:,1].sum()), bootstrap_unit=p.bootstrap_unit,
                bootstrap_groups=len(groups), stage_accounting=p.audit,
                schedule_sha256=digest([(r.id,r.a,r.b,r.group) for r in B.rows]),
                outcome_sha256=digest([(r.id,r.y2) for r in B.rows]),
                grouped_edges=[dict(models=list(e),n=int(nn),w=float(ww),caps=cs.tolist())
                               for e,nn,ww,cs in zip(B.edges,B.n,B.w,B.caps,strict=True)],
                scores=B.clean.theta.tolist(), fit=B.clean.receipt(), leader=B.ids[B.order[0]],
                runner_up=B.ids[B.order[1]], clean_min_leader_gap=float(B.clean_gap[B.order[1]]),
                clean_gap_guard=B.guard(B.clean), clean_unique=B.eligible,
                baseline_status='eligible' if B.eligible else 'baseline_ambiguous',
                clean_runner_up_sign=B.clean_signs[0])


def compute_budget(B,pairs,m,phase,effort):
    rows, timings = [],[]
    for p in pairs:
        s = perf_counter()
        row,t = p.run(m)
        rows.append(dict(**row,phase=phase,board=B.panel.name,ridge=B.design.ridge))
        timings.append(dict(board=B.panel.name, ridge=B.design.ridge, cap=m, target=row['target'],
                            phase=phase, fixed_elapsed=perf_counter()-s, seconds_by_arm=t, adaptive_seconds=0.))
    if effort and rows and budget_decision(rows)['adjudication']=='unresolved':
        # Eligibility for extra work is a board decision; retain all fixed rows.
        for p,r,t in zip(pairs,rows,timings,strict=True):
            if r['certified_non_overtake'] or overtake_candidates(r):
                continue
            t['adaptive_seconds'] = p.strengthen(m,r,PLAN['optional_refits'])
    return rows,timings


def all_decisions(grid, B):
    out = {}
    rm = radius(grid)
    for m,rows in grid.items():
        d = budget_decision(rows)
        if rm['L'] is not None and rm['U'] is not None and rm['U']<=m:
            d['top1_with_cross_cap_evidence'] = 'confirmed_exposure'
        elif rm['L'] is not None and m<rm['L']:
            d['top1_with_cross_cap_evidence'] = 'confirmed_non_overtake'
        else:
            d['top1_with_cross_cap_evidence'] = d['adjudication']
        d.update(cap=m,actual_fraction=m/B.N)
        out[str(m)] = d
    return out


def checked_inventory(root, files, key):
    path = root/'receipt.json'
    if not path.exists():
        return False
    rec = json.loads(path.read_bytes())
    if rec['key']!=key:
        return False
    return all((root/f).is_file() and sha(root/f)==rec['files'].get(f) for f in files)


FILES = ('manifest.json','budgets.jsonl.gz','uniform.jsonl.gz','bootstrap.jsonl.gz','summary.json','timing.json')


def config(job):
    board,ridge,path,key,mode,no_resume = job
    root = Path(path)
    if not no_resume and checked_inventory(root,FILES,key):
        print('reused validated',board,ridge,flush=True)
        return
    t0 = perf_counter()
    task_history = root/'attempts'/f'{os.getpid()}-{int(os.stat(__file__).st_mtime_ns)}.json'
    write(task_history,dict(key=key,state='started',pid=os.getpid(),env=ENV))
    try:
        p = PANELS[board]
        B = Board(p,ridge)
        pairs = [Pair(B,B.lead,j) for j in B.order[1:]] if B.eligible else []
        t1 = perf_counter()
        labels = initial_grid(B.N)
        n0 = B.N//100
        primary = mode=='production' and board in PRIMARY and ridge==1.
        asked = sorted(labels)
        grid,ts = {}, []
        for m in asked:
            effort = (m==n0 and mode=='production')
            grid[m],times = compute_budget(B,pairs,m,'default_grid',effort)
            ts.extend(times)
        extra_log = []
        # Resolves brackets at additional integer counts without choosing a new
        # target after outcomes. MT gets only its specific decision-directed log.
        if primary and board not in MT and B.eligible:
            for it in range(PLAN['non_mt_extra_per_observed_primary']):
                r = radius(grid)
                low, high = r['L'], r['U']
                # Use only known bracket interior (no added arbitrary search ceiling).
                if high is None or high<=low:
                    break
                untested = [m for m in range(low,high) if m not in grid]
                if not untested:
                    break
                bands = [[untested[0]]]
                for m in untested[1:]:
                    if m==bands[-1][-1]+1:
                        bands[-1].append(m)
                    else:
                        bands.append([m])
                band = min(bands,key=lambda a:(-len(a),a[0]))
                m = (band[0]+band[-1])//2
                grid[m],times = compute_budget(B,pairs,m,'non_mt_radius_tightening',False)
                ts.extend(times)
                extra_log.append(dict(step=it+1,cap=m,before=r,after=radius(grid)))
        t2 = perf_counter()
        n = PLAN['draws'] if mode=='production' else 40
        us, ur = {}, []
        noise_grid = asked if primary or mode=='development' else [n0]
        for m in noise_grid:
            rs = [uniform_draw(B,m,k,PLAN['root_seed']) for k in range(n)] if m else []
            ur.extend(rs)
            us[str(m)] = uniform_summary(rs,B,m,n,PLAN['alpha'],family=primary and m==n0)
        t3 = perf_counter()
        boot = Bootstrap(B)
        br = [boot.draw(k,PLAN['root_seed']) for k in range(n)]
        fit = manifest(B)
        out = dict(board=board,ridge=ridge,default_caps={str(k):v for k,v in labels.items()},
                   primary=primary,one_percent_cap=n0,eligible_N=B.N,radius=radius(grid),
                   radius_after_default_grid=radius({m:grid[m] for m in asked}),
                   budgets=all_decisions(grid,B), non_mt_extra_log=extra_log,
                   uniform=us,bootstrap=bootstrap_summary(br),
                   measured_phases='timing.json')
        write(root/'manifest.json',fit)
        write_rows(root/'budgets.jsonl.gz',[r for m,rows in sorted(grid.items()) for r in rows])
        write_rows(root/'uniform.jsonl.gz',ur)
        write_rows(root/'bootstrap.jsonl.gz',br)
        write(root/'summary.json',out)
        write(root/'timing.json',dict(preparation_seconds=t1-t0,fixed_and_extra_budget_seconds=t2-t1,
                uniform_seconds=t3-t2,bootstrap_and_write_seconds=perf_counter()-t3,
                overall_seconds=perf_counter()-t0, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                fit_elapsed=ts, pair_preparation=[dict(target=[B.ids[p.i],B.ids[p.j]],seconds=p.seconds) for p in pairs]))
        write(root/'receipt.json',dict(key=key,exit_status=0, files={f:sha(root/f) for f in FILES}))
        write(task_history,dict(key=key,state='complete',pid=os.getpid(),env=ENV))
        print(board,ridge,'N',B.N,'M',n0,'L-U',out['radius']['L'],out['radius']['U'],
              'D/U',us[str(n0)]['D'],us[str(n0)]['U'],'total_s',round(perf_counter()-t0,2),flush=True)
    except Exception:
        write(task_history,dict(key=key,state='failed',pid=os.getpid(),env=ENV,error=traceback.format_exc()))
        raise


def common_pairs(boards, budgets):
    targets = sorted({tuple(sorted(B.ids[j] for j in B.order[:2])) for B in boards})
    all_rows = []
    summary = []
    times = []
    for B in boards:
        for a,b in targets:
            i,j = B.ids.index(a),B.ids.index(b)
            status = B.sign(B.clean,B.n,B.w,i,j)
            g = float(B.clean.theta[i]-B.clean.theta[j])
            if status == 'strict_overtake':
                i,j = j,i
            rs = {}
            if status in ('strict_lead','strict_overtake'):
                p = Pair(B,i,j)
                for m in budgets:
                    rows,ts = compute_budget(B,[p],m,'mt_common_pair',False)
                    for r in rows:
                        r['canonical_pair'] = [a,b]
                        r['canonical_gap'] = g
                    all_rows.extend(rows)
                    times.extend(ts)
                    rs[m] = rows
            summary.append(dict(board=B.panel.name,pair=[a,b],canonical_gap=g,clean_sign=status,
                                clean_order=[B.ids[i],B.ids[j]] if rs else None,
                                radius=radius(rs),decisions=all_decisions(rs,B)))
    return all_rows, summary, times


def letter_m(RD):
    return {'radius':RD,'best_witness':RD.get('best_witness'),
            'least_certified_challengers':RD.get('least_certified_challengers')}


def matched(out, prefix, configs, queries):
    names = [f'{s}{prefix}' for s in MT]
    B = [Board(PANELS[name],1.) for name in names]
    assert B[0].N==B[1].N and B[0].ids==B[1].ids and np.array_equal(B[0].n,B[1].n)
    assert [r.id for r in B[0].rows] == [r.id for r in B[1].rows]
    N = B[0].N
    caps = initial_grid(N)
    grids = []
    pairs = []
    for X,name in zip(B,names,strict=True):
        grid = {m:[] for m in caps}
        for r in read_rows(configs[name,1.]/'budgets.jsonl.gz'):
            grid.setdefault(r['cap'],[]).append(r)
        grids.append(grid)
        pairs.append([Pair(X,X.lead,j) for j in X.order[1:]] if X.eligible else [])
    endpoints = [radius(g) for g in grids]
    status = mt_difference(*endpoints,N)
    before = dict(**status,human=endpoints[0],gpt4=endpoints[1])
    log,extra,ts = [], [],[]
    for k in range(queries):
        if status['status']!='unresolved':
            break
        choice = next_mt_query(*endpoints,N,*grids,ceil_div=PLAN['mt_extra_ceiling_denominator'])
        if choice is None:
            break
        b,m,reason = choice
        new,t = compute_budget(B[b],pairs[b],m,'mt_tightening',True)
        grids[b][m] = new
        extra.extend(new)
        ts.extend(t)
        previous = endpoints
        endpoints = [radius(g) for g in grids]
        new_status = mt_difference(*endpoints,N)
        log.append(dict(step=k+1,board=names[b],cap=m,reason=reason,before=status,after=new_status,
                        before_brackets=previous,after_brackets=endpoints,verdict=budget_decision(new)))
        status = new_status
    if status['status'] != 'unresolved':
        stop = 'comparison_decided_or_undefined'
    elif not queries:
        stop = 'shared_query_budget_exhausted_before_variant'
    elif len(log)==queries:
        stop = 'extra_query_limit'
    else:
        stop = 'no_admissible_unqueried_budget'
    paired_rows, common_summary, common_times = common_pairs(B,sorted(caps))
    for x in common_summary:
        matches = [r for r in common_summary if r['board']!=x['board'] and r['pair']==x['pair']]
        x['opposite_clean_order_across_boards'] = bool(matches and x['clean_order'] and matches[0]['clean_order'] and
                                                    x['clean_order']!=matches[0]['clean_order'])
    result = dict(**status, before_extra_queries=before,after_extra_queries=status,
                  human=letter_m(endpoints[0]),gpt4=letter_m(endpoints[1]), shared_schedule=True,
                  own_leaders=[b.ids[b.lead] for b in B],own_runners_up=[b.ids[b.order[1]] for b in B],
                  shared_response_hash=B[0].panel.audit['both_response_hash'],
                  inconsistent_eligible=B[0].panel.audit['inconsistent_gpt_eligible'],
                  inconsistent_excluded=B[0].panel.audit['inconsistent_gpt_excluded'],
                  max_integer_query_count=queries, query_ceiling=N//PLAN['mt_extra_ceiling_denominator'],
                  query_stop=stop, query_log=log, common_pair_diagnostic=common_summary,
                  primary=[dict(board=b.panel.name,radius=r,decisions=all_decisions(g,b))
                           for b,r,g in zip(B,endpoints,grids,strict=True)])
    out.mkdir(parents=True,exist_ok=True)
    write(out/'summary.json',result)
    write_rows(out/'extra_queries.jsonl.gz',extra)
    write_rows(out/'common_pairs.jsonl.gz',paired_rows)
    write(out/'timing.json',dict(extra=ts,common_pairs=common_times))
    print('MT match',prefix or 'primary',status,'queries',len(log),flush=True)
    return result


def main(args):
    global PANELS,PINS
    started = perf_counter()
    if args.workers not in range(1,5):
        raise ValueError('CPU contract: 1–4 workers')
    production = args.stage=='production'
    PANELS,PINS = load(args.data,development=not production)
    source = {f:sha(HERE/f) for f in SOURCE_NAMES}
    root = args.out.resolve()
    root.mkdir(parents=True,exist_ok=True)
    configurations = ([(b,1.) for b in PRIMARY] +
                      [(b,float(r)) for r in PLAN['ridge_sensitivity'] for b in PRIMARY] +
                      [(b,1.) for b in PLAN['sensitivity_boards']]) if production else [(b,1.) for b in PLAN['development']]
    name_for = {(b,r):root/'configs'/f'{b}_r{r:g}' for b,r in configurations}
    experiment_key = dict(inputs=PINS,source=source,env=ENV,stage=args.stage)
    jobs = [(b,r,str(name_for[b,r]),digest([experiment_key,b,r]),args.stage,args.no_resume)
            for b,r in configurations]
    inventory = dict(experiment=experiment_key, configurations=[dict(board=b,ridge=r, key=key,
                    dir=str(Path(path).relative_to(root))) for b,r,path,key,_,_ in jobs])
    write(root/'planned.json',inventory)
    if not production:
        or_rows,or_summary = audit(PANELS)
        write_rows(root/'oracle_cases.jsonl.gz',or_rows)
        write(root/'oracle_summary.json',or_summary)
        print('oracle validated',len(or_rows),'states across',len(or_summary),'fixtures',flush=True)
    if args.workers==1:
        for j in jobs:
            config(j)
    else:
        with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context('fork')) as pool:
            list(pool.map(config,jobs))
    results = [json.loads((name_for[b,r]/'summary.json').read_bytes()) for b,r in configurations]
    primary_results = []
    if production:
        remaining = PLAN['mt_extra_total']
        matches = {}
        for variant in PLAN['mt_extra_order']:
            prefix = '' if variant=='primary' else '-'+variant
            outcome = matched(root/'matched'/variant,prefix,name_for,remaining)
            matches[variant] = outcome
            remaining -= len(outcome['query_log'])
        mt = matches['primary']
        mm = {x['board']:x for x in mt['primary']}
        for res in results:
            if not res['primary']:
                continue
            M = str(res['one_percent_cap'])
            uniform = res['uniform'][M]
            mt_row = mm.get(res['board'])
            rr = res['radius'] if mt_row is None else mt_row['radius']
            det = res['budgets'][M] if mt_row is None else mt_row['decisions'][M]
            real = det['top1_with_cross_cap_evidence']
            adjusted = uniform.get('separate_family_cp')
            if real=='confirmed_exposure' and adjusted is not None and adjusted[1]<PLAN['risk_reference']:
                E2 = 'supported_on_this_board'
            elif real=='confirmed_non_overtake' or (adjusted is not None and adjusted[0]>=PLAN['risk_reference']):
                E2 = 'no_targeted_low_uniform_contrast_on_this_board'
            else:
                E2 = 'unresolved_on_this_board'
            primary_results.append(dict(board=res['board'], eligible_N=res['eligible_N'], one_percent_cap=int(M),
                                        radius=rr,at_one_percent=det,uniform=uniform,
                                        bootstrap=res['bootstrap'],E2=E2))
        E2 = ('supported' if any(r['E2'].startswith('supported') for r in primary_results) else
              ('rule_rejected' if all(r['E2'].startswith('no_targeted') for r in primary_results) else 'unresolved'))
        write(root/'headline.json',dict(E2=E2,E3=mt['after_extra_queries'],five_boards=primary_results,
                                        matched_query_count_total=PLAN['mt_extra_total']-remaining,
                                        matched_paths=[f'matched/{v}/summary.json' for v in PLAN['mt_extra_order']]))
    write(root/'all_config_summaries.json',results)
    stable = sorted(f for f in root.rglob('*') if f.is_file() and 'attempts' not in f.parts and
                    not f.name.endswith('.partial') and f.name not in ('inventory.json','walltime.json'))
    write(root/'walltime.json',dict(stage=args.stage,workers=args.workers,elapsed_seconds=perf_counter()-started,
                                   parent_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    write(root/'inventory.json',dict(verified_files={str(f.relative_to(root)):sha(f) for f in stable},
              exact_science_paths=[str(f.relative_to(root)) for f in stable if f.name not in ('timing.json','receipt.json')]))
    print('completed',args.stage,'seconds',round(perf_counter()-started,2),flush=True)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=HERE/'data')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--stage',choices=['production','development'],required=True)
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--no-resume',action='store_true')
    main(ap.parse_args())
