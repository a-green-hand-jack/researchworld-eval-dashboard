"""CPU batch driver: core audit, expert panels, paired question strata, and random/bootstraps."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import contextmanager
import gzip
import hashlib
import io
from itertools import combinations
import json
import math
from pathlib import Path
import platform
from time import perf_counter, process_time

import numpy as np
import pandas
import pyarrow
import scipy

from .audit import case_audit,state
from .inputs import SOURCES,check,load,local_file
from .model import Editable,Schedule,leader_result,noise_leader_result,robust_leader,sign

SEED = 20261205
BASE = .01
LARGE = 1.
ABSOLUTE = (0,1,2,5,10,20,50)
BPS = (1,5,10,25,50,100)


def rng(*route):
    return np.random.default_rng(np.random.SeedSequence([SEED,*route]))


def anchors(N,M):
    for k in ABSOLUTE:
        yield dict(family='absolute',anchor=k,k=k)
    for label,n in [('fit_bps',N),('editable_bps',M)]:
        for bp in BPS:
            yield dict(family=label,anchor=bp,k=n*bp//10000 if n else None)


def budget_states(case):
    for x in anchors(case['fit_rows'],case['editable_rows']):
        k = x['k']
        yield dict(x, k_over_N=None if k is None else k/case['fit_rows'],
                    k_over_M=None if k is None or not case['editable_rows'] else k/case['editable_rows'],
                    random_feasible=k is not None and k<=case['editable_rows'],
                    state='undefined_denominator' if k is None else state(case['L'],case['U'],case['resolution'],k))


@contextmanager
def writer(directory,name):
    directory.mkdir(parents=True,exist_ok=True)
    f = directory/f'{name}.jsonl.gz'
    temp = f.with_suffix('.tmp')
    with temp.open('wb') as b:
        with gzip.GzipFile(filename='',fileobj=b,mode='wb',mtime=0) as z:
            with io.TextIOWrapper(z,encoding='utf-8') as h:
                def emit(row):
                    h.write(json.dumps(row,allow_nan=False,separators=(',',':'))+'\n')
                yield emit
    temp.replace(f)


def read(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:
        for line in f:
            yield json.loads(line)


def rank_info(model,fit):
    order = np.lexsort((np.arange(len(fit.scores)),-fit.scores))
    leader = robust_leader(fit)
    return order,leader,dict(fit_ok=fit.converged,fit_residual=fit.residual,fit_gap_error=fit.gap_error,
                            leader=None if leader is None else model.names[leader],
                            scores=dict(zip(model.names,fit.scores.tolist())),
                            numerically_sorted=list(np.asarray(model.names)[order]))


def assemble_leader(rows, model, ed, leader):
    if leader is None:
        return dict(L=None,U=None,resolution='baseline_unresolved',leader=None,case_count=0,
                    fit_rows=model.N,editable_rows=ed.M)
    matches = [r for r in rows if 'leader' in r['roles']]
    eligible = [x for x in matches if x['resolution']!='unreachable']
    assert len(matches) == model.m-1 and all(x['resolution']!='baseline_unresolved' for x in matches)
    lows = [x['L'] for x in eligible]
    ups = [x['U'] for x in eligible if x['U'] is not None]
    lo,hi = min(lows,default=None),min(ups,default=None)
    resolution = ('unreachable' if not eligible else 'open' if hi is None else
                  'exact' if lo==hi else 'interval')
    return dict(L=lo,U=hi,resolution=resolution,leader=model.names[leader],case_count=len(matches),
                fit_rows=model.N,editable_rows=ed.M,
                lower_challengers=[x['lower_model'] for x in eligible if x['L']==lo],
                upper_challengers=[] if hi is None else [x['lower_model'] for x in eligible if x['U']==hi])


def audit(rows,mask,tags,*,question_mode=False,model=None,fit=None):
    if model is None:
        model = Schedule.from_rows(rows,tags['ridge'])
    if fit is None:
        fit = model.refit()
    ord_,leader,ranks = rank_info(model,fit)
    ed = Editable(model,rows,mask)
    adj = {tuple(sorted((int(i),int(j)))) for i,j in zip(ord_[:-1],ord_[1:])}
    leader_pairs = set() if leader is None else {tuple(sorted((leader,j))) for j in range(model.m) if j!=leader}
    combos = sorted(adj|leader_pairs) if tags['regime']=='arena' else list(combinations(range(model.m),2))
    cases = []
    for i,j in combos:
        roles = (['adjacent'] if (i,j) in adj else []) + (['leader'] if (i,j) in leader_pairs else [])
        if tags['regime']!='arena':
            roles.append('named')
        case = case_audit(model,fit,ed,i,j,exact_cap=64 if question_mode else 512,
                          adaptive_cap=64 if question_mode else 192,dense=64 if question_mode else 128)
        cases.append(dict(tags,**{'roles':roles},**case))
    lead = dict(tags,**assemble_leader(cases,model,ed,leader))
    assert sum('adjacent' in x['roles'] for x in cases)==model.m-1
    panel = dict(tags,**ranks,**model.graph(),fit_rows=model.N,editable_rows=ed.M,
                 originally_decisive=int(np.sum(rows.y!=.5)),ties=int(np.sum(rows.y==.5)),
                 ties_inconsistent=int(rows.inconsistent.sum()),ordinary_ties=int(np.sum((rows.y==.5)&~rows.inconsistent)),
                 questions=None if rows.question is None else len(np.unique(rows.question)),
                 strict_named_cases=sum(x['resolution']!='baseline_unresolved' for x in cases),
                 case_count=len(cases))
    return cases,lead,panel


def extended(L,U,resolution):
    if resolution=='unreachable':
        return math.inf,math.inf
    if resolution=='baseline_unresolved':
        return None,None
    return L, math.inf if U is None else U


def diff(h,g):
    hl,hu = extended(h['L'],h['U'],h['resolution'])
    gl,gu = extended(g['L'],g['U'],g['resolution'])
    ambiguity = None
    if hl is None or gl is None:
        ambiguity = 'baseline_unresolved'
    elif math.isinf(hu) and math.isinf(gu):
        ambiguity = 'undefined_infinite_difference_possible'
    if ambiguity:
        return dict(diff_L=None,diff_U=None,diff_sign=ambiguity)
    lo,hi = hl-gu,hu-gl
    encode = lambda x: ('+inf' if x>0 else '-inf') if math.isinf(x) else x
    sign = 'human_larger' if lo>0 else 'gpt4_larger' if hi<0 else 'exact_equal' if lo==hi==0 else 'unresolved'
    return dict(diff_L=encode(lo),diff_U=encode(hi),diff_sign=sign)


def joined(h,g,kind):
    assert (h['sample'],h['rep'],h['variant'],h['ridge'],h['mask']) == (g['sample'],g['rep'],g['variant'],g['ridge'],g['mask'])
    keys = ['sample','rep','variant','ridge','mask','fit_rows']
    info = {k:h[k] for k in keys}
    for side,case in [('human',h),('gpt4',g)]:
        info.update({f'{side}_{k}':case[k] for k in ['L','U','resolution','editable_rows']})
    if kind=='named':
        assert (h['model_i'],h['model_j'])==(g['model_i'],g['model_j'])
        info.update(model_i=h['model_i'],model_j=h['model_j'],human_order=h['named_order'],gpt4_order=g['named_order'])
        info['same_original_direction'] = None if (h['named_order'] not in ('positive','negative') or g['named_order'] not in ('positive','negative')) else h['named_order']==g['named_order']
    else:
        info.update(human_leader=h['leader'],gpt4_leader=g['leader'])
        info['same_original_direction'] = None if h['leader'] is None or g['leader'] is None else h['leader']==g['leader']
    return dict(info,kind=kind,**diff(h,g))


def matched_audit(h,g,sample,rep,variant='primary',ridge=BASE):
    shared = (h.y!=.5)&(g.y!=.5)
    models = [Schedule.from_rows(rows,ridge) for rows in (h,g)]
    fits = [m.refit() for m in models]
    for mask in ('all','shared'):
        outs = []
        for regime,rows,model,fit in zip(('matched_human','matched_gpt4'),(h,g),models,fits):
            tags = dict(sample=sample,rep=rep,variant=variant,ridge=ridge,mask=mask,regime=regime)
            outs.append(audit(rows,rows.y!=.5 if mask=='all' else shared,tags,
                              question_mode=sample=='question',model=model,fit=fit))
        (hc,hl,hp),(gc,gl,gp) = outs
        if mask=='shared':
            assert hp['editable_rows']==gp['editable_rows']==int(shared.sum())
        yield hc+gc,[hl,gl],[hp,gp],[joined(a,b,'named') for a,b in zip(hc,gc)]+[joined(hl,gl,'leader')]


def question_indices(rows, random):
    keys = np.unique(rows.question)
    groups = [np.flatnonzero(rows.question==q) for q in keys]
    return np.concatenate([groups[i] for i in random.integers(0,len(keys),size=len(keys))])


def stage_audit(panels,matched,args):
    from contextlib import ExitStack
    h0,g0 = matched.draw(rng(1,0))
    with ExitStack() as s:
        c,l,p,d = [s.enter_context(writer(args.out,name)) for name in ('cases','leaders','panels','paired')]
        def emit(outs):
            for wr,rr in zip((c,l,p,d),outs):
                for row in rr:
                    wr(row)
        if args.stage=='core':
            for ridge in (BASE,LARGE):
                variant = 'primary' if ridge==BASE else 'ridge_1'
                for regime,rows in panels.items():
                    r = audit(rows,rows.y!=.5,dict(sample='native',rep=0,variant=variant,ridge=ridge,mask='all',regime=regime))
                    emit((r[0],[r[1]],[r[2]],[]))
                for x in matched_audit(h0,g0,'panel',0,variant,ridge):
                    emit(x)
            ix = ~(h0.inconsistent|g0.inconsistent)
            for x in matched_audit(h0.select(ix),g0.select(ix),'panel',0,'exclude_inconsistent'):
                emit(x)
        if args.stage=='panel':
            for rep in range(args.start,args.stop):
                for x in matched_audit(*matched.draw(rng(1,rep)),'panel',rep):
                    emit(x)
        if args.stage=='question':
            for rep in range(args.start,args.stop):
                ix = question_indices(h0,rng(2,rep))
                for x in matched_audit(h0.select(ix),g0.select(ix),'question',rep):
                    emit(x)


def draw_noise(rows_group,masks,emit,sim,index):
    kset = sorted({x['k'] for x in anchors(len(rows_group[0][1].y),1) if x['family']!='editable_bps'})
    packs = []
    for (regime,rows),mask in zip(rows_group,masks):
        model = Schedule.from_rows(rows,BASE)
        fit = model.refit()
        ed = Editable(model,rows,mask)
        packs.append((regime,model,fit,ed,robust_leader(fit),np.flatnonzero(ed.mask)))
    if len(packs)==2:
        np.testing.assert_array_equal(packs[0][-1],packs[1][-1])
    for k in kset:
        if k==0 or k>len(packs[0][-1]):
            continue
        locations = packs[0][-1]
        random = rng(3,index,k)
        for rep in range(sim):
            ids = random.choice(locations,size=k,replace=False)
            for regime,m,f,e,lead,_ in packs:
                wins = e.row_outcome(m,ids)
                refit = m.refit(wins,start=f.scores)
                post = robust_leader(refit)
                st = noise_leader_result(lead,refit,m,wins)
                emit(dict(regime=regime,mask='shared' if len(packs)==2 else 'all',k=k,rep=rep,
                          baseline_leader=None if lead is None else m.names[lead],
                          refit_leader=None if post is None else m.names[post],
                          fit_rows=m.N,editable_rows=e.M,status=st,residual=refit.residual,
                          fit_ok=refit.converged,iterations=refit.iterations))


def stage_noise(panels,matched,args):
    h,g = matched.draw(rng(1,0))
    with writer(args.out,'noise') as emit:
        groups = {**panels,'matched_human':h,'matched_gpt4':g}
        for index,regime in enumerate(('arena','matched_gpt4','matched_human','mt_gpt4','mt_human')):
            if regime in groups and (args.regime is None or args.regime==regime):
                rows = groups[regime]
                draw_noise([(regime,rows)],[rows.y!=.5],emit,args.sim,index)
        common = (h.y!=.5)&(g.y!=.5)
        if args.regime is None or args.regime=='shared':
            draw_noise([('matched_human',h),('matched_gpt4',g)],[common,common],emit,args.sim,10)


def boot_row_sampler(rows):
    # Multinomial exactly reproduces resampling rows with replacement after
    # grouping by all fit-relevant row attributes (canonical pair and outcome).
    ix = ((rows.a*len(rows.names)+rows.b)*3+2*rows.y).astype(int)
    _,unique,counts = np.unique(ix,return_index=True,return_counts=True)
    return rows.select(unique),counts


def one_boot(rows,fit,model,index,rep,emit,regime):
    n = len(rows.y)
    if rows.question is None:
        unique, counts = index
        weights = rng(4,0,rep).multinomial(n,counts/n)
        boot = Schedule.from_rows(unique,BASE,weights)
    else:
        boot = Schedule.from_rows(rows.select(question_indices(rows,rng(4,index,rep))),BASE)
    ff = boot.refit(start=fit.scores)
    leader = robust_leader(ff)
    nominal = robust_leader(fit)
    emit(dict(regime=regime,rep=rep,unit='row' if rows.question is None else 'question',
              reference_leader=None if nominal is None else model.names[nominal],
              leader=None if leader is None else model.names[leader],fit_rows=boot.N,
              status=leader_result(nominal,ff),residual=ff.residual,fit_ok=ff.converged,
              scores=dict(zip(model.names,ff.scores.tolist()))))


def stage_boot(panels,args):
    with writer(args.out,'bootstrap') as emit:
        for index,regime in enumerate(('arena','mt_gpt4','mt_human'),1):
            if regime not in panels or (args.regime is not None and regime!=args.regime):
                continue
            rows = panels[regime]
            model = Schedule.from_rows(rows,BASE)
            f = model.refit()
            idx = boot_row_sampler(rows) if rows.question is None else index
            for rep in range(args.sim):
                one_boot(rows,f,model,idx,rep,emit,regime)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('--stage',required=True,choices=['core','panel','question','noise','bootstrap'])
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--start',type=int,default=1)
    p.add_argument('--stop',type=int,default=100)
    p.add_argument('--sim',type=int)
    p.add_argument('--regime',choices=['arena','mt_human','mt_gpt4','matched_human','matched_gpt4','shared'])
    p.add_argument('--mt-only',action='store_true',help='development only; omits Arena')
    a = p.parse_args()
    if a.sim is None:
        a.sim = 1000 if a.stage=='bootstrap' else 2000
    start,cpu = perf_counter(),process_time()
    assert not a.out.exists() or not (a.out/'run.json').exists(), 'Use a new output path.'
    if a.stage in ('panel','question') and not (a.start<a.stop and a.start >= (1 if a.stage=='panel' else 0)):
        p.error('invalid range')
    need_arena = not a.mt_only and a.stage in ('core','bootstrap','noise') and a.regime in (None,'arena')
    for k,v in SOURCES.items():
        if k!='arena' or need_arena:
            check(local_file(a.data,k),*v[-2:])
    native,matched,metadata = load(a.data,arena=need_arena)
    if a.stage in ('core','panel','question'):
        stage_audit(native,matched,a)
    elif a.stage=='noise':
        stage_noise(native,matched,a)
    else:
        stage_boot(native,a)
    a.out.mkdir(parents=True,exist_ok=True)
    hashes = {name:hashlib.sha256(Path(__file__).with_name(f'{name}.py').read_bytes()).hexdigest()
              for name in ('inputs','model','audit','run')}
    info = dict(stage=a.stage,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                pandas=pandas.__version__,pyarrow=pyarrow.__version__,seed=SEED,start=a.start,stop=a.stop,
                sim=a.sim,regime=a.regime,development_mt_only=a.mt_only,
                wall_seconds=perf_counter()-start,cpu_seconds=process_time()-cpu,source_sha256=hashes)
    (a.out/'run.json').write_text(json.dumps(info,indent=2)+'\n')
    if a.stage=='core':
        (a.out/'inputs.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(info),flush=True)


if __name__ == '__main__':
    main()
