"""Lock calibration, score held-out exact games, and measure uncached request timing."""
import argparse
import math
from pathlib import Path
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .data import key
from .game import Game, _exhaustive_design, exact_tree
from .models import predictive_performance
from .pilot import elapsed
from .protocol import (FOCUS, BUFFER_COVERAGE, REPEATS, EVAL, DEDICATED, LATENCY_N, Study, seed_for, schedules,
                       matrix, check_lock, digest, read_json, write_json)
from .samplers import PAIRS, booked, display_codes, explain, quantize, ranks

GATES = ('raw_margin','max_se_margin','min_contrast')


def rng_u(*parts):
    return (key(*parts)>>11) / 2**53


def fit_threshold(scores, target):
    vals=np.asarray(scores, dtype=float)
    ok=vals[np.isfinite(vals)]
    need=target*len(vals)
    # Round only floating artifacts from integer coverage proportions.
    if abs(need-round(need))<1e-12: need=float(round(need))
    base={'target':float(target),'calibration_n':len(vals),'finite_n':len(ok),'attainable':need<=len(ok)}
    if need==0:
        return dict(base,mode='none',cut=None,tie_probability=0.,expected_calibration_coverage=0.)
    if need>=len(ok):
        return dict(base,mode='all_finite',cut=None,tie_probability=1.,expected_calibration_coverage=len(ok)/len(vals))
    cut=np.sort(ok)[::-1][math.ceil(need)-1]
    p=float((need-np.sum(ok>cut))/np.sum(ok==cut))
    return dict(base,mode='threshold',cut=float(cut),tie_probability=p,expected_calibration_coverage=float(need/len(vals)))


def match_random(emit,target):
    eligible=int(np.sum(emit)); n=len(emit)
    q=min(1.,target*n/eligible) if eligible else 0.
    return {'target':float(target),'calibration_n':n,'finite_n':eligible,'attainable':bool(target*n<=eligible+1e-12),
            'mode':'random','cut':None,'tie_probability':q,'expected_calibration_coverage':q*eligible/n}


def apply_threshold(scores, rule, random_u):
    scores=np.asarray(scores,dtype=float); ok=np.isfinite(scores)
    if rule['mode']=='none': return np.zeros(len(scores),dtype=bool)
    if rule['mode']=='all_finite': return ok
    if rule['mode']=='random': return ok&(random_u<rule['tie_probability'])
    return ok&((scores>rule['cut'])|((scores==rule['cut'])&(random_u<rule['tie_probability'])))


def calibration(work,pilot,out):
    dev=read_json(pilot/'development_lock.json'); check_lock(work,dev)
    batches=[]; policies=[]
    for dataset,name in matrix(False):
        study=Study(work,dataset,name)
        for pairs in PAIRS:
            focus=(dataset,name,pairs)==FOCUS
            cal_n=(dev['acs_cal_n_focal'] if focus else dev['acs_cal_n_base']) if dataset=='acs' else 150
            ids=study.cohort('cal',cal_n=cal_n)
            w=time.perf_counter(); t=time.process_time()
            observations=[]
            for i,(c,x) in enumerate(zip(ids,study.rows(ids))):
                seed=seed_for(dataset,name,c,'antithetic',pairs,DEDICATED,'cal')
                row=dict(dataset=dataset,model=name,pairs=pairs,case_index=i,rep=DEDICATED,seed_hex=f'{seed:016x}')
                answer,msg=run_attempt(study,x,'antithetic',pairs,seed)
                row.update(emitted=answer is not None,failure=msg)
                if answer is not None: row.update(answer.scores)
                observations.append(row)
            cal=pd.DataFrame(observations)
            t,w=time.process_time()-t,time.perf_counter()-w
            target=float(cal['split_half'].eq(True).mean()) if 'split_half' in cal else 0.
            scores={s:cal.get(s,pd.Series(np.full(len(cal),np.nan))).to_numpy() for s in GATES}
            rules={s+'_match':fit_threshold(scores[s],target) for s in GATES}
            rules['min_contrast_65']=fit_threshold(scores['min_contrast'],BUFFER_COVERAGE)
            rules['random_match']=match_random(cal.emitted.to_numpy(),target)
            policies.append(dict(dataset=dataset,model=name,pairs=pairs,cal_wall_s=w,cal_cpu_s=t,split_target=target,
                                 calibration_n=len(cal),emitted_n=int(cal.emitted.sum()),split_accepted_n=int(round(target*len(cal))),rules=rules))
            batches.append(cal)
            print('calibration',dataset,name,pairs,len(cal),flush=True)
    out.mkdir(parents=True,exist_ok=True)
    path=out/'cases'/'calibration.parquet'; path.parent.mkdir(parents=True,exist_ok=True)
    pd.concat(batches,ignore_index=True).to_parquet(path,index=False)
    write_json(out/'calibration_lock.json',dict(version='calibration-lock-v1',development_lock_sha256=digest(pilot/'development_lock.json'),
                                                observations_sha256=digest(path),calibration_replicate=DEDICATED,rules=policies,
                                                threshold_note='Use score>cut, with locked probability on equality. Unattainable targets display on all finite eligible attempts, flagged. Test RNG separately keyed. No exact or test outcomes entered calibration.'))


def require_cal(work,pilot,out):
    d=read_json(pilot/'development_lock.json'); check_lock(work,d)
    lock=read_json(out/'calibration_lock.json')
    if lock['development_lock_sha256']!=digest(pilot/'development_lock.json') or lock['observations_sha256']!=digest(out/'cases'/'calibration.parquet'):
        raise RuntimeError('Calibrated thresholds not tied to the frozen development lock and calibration observations')
    return d,lock


def run_attempt(study,x,method,pairs,seed,cache=None):
    try:
        a=explain(method,Game(study.score,x,study.b,cache),pairs,seed,study.q)
        if not np.isfinite(a.phi).all(): return None, 'nonfinite_attribution'
        if a.unique_masks>a.requested_masks or a.reused_masks+a.skipped_masks+a.unique_masks!=a.requested_masks:
            raise RuntimeError('booked, distinct, reused, and skipped mask counts disagree')
        return a,''
    except (FloatingPointError, np.linalg.LinAlgError, TimeoutError) as exc:
        return None,type(exc).__name__


def attempt_row(study,x,idx,method,pairs,seed,rep,ref,cache):
    a,msg=run_attempt(study,x,method,pairs,seed,cache)
    out=dict(dataset=study.dataset,model=study.name,case_index=idx,method=method,pairs=pairs,rep=rep,seed_hex=f'{seed:016x}',
             emitted=a is not None,failure=msg,booked_masks=booked(study.d,pairs))
    if a is None:
        out.update(signed_correct=False,unsigned_correct=False,tol01_correct=False,tol05_correct=False)
        return out
    signed,unsigned=display_codes(a.phi,study.q)
    ustar=display_codes(ref,study.q)[1]
    rstar=display_codes(ref,study.q)[0]
    delta=a.phi-ref
    a_set=ranks(a.phi,study.q)[:3]
    is_in=np.zeros(study.d,dtype=bool); is_in[a_set]=True
    worst_rank_gap=float(np.max(np.abs(ref[~is_in]))-np.min(np.abs(ref[is_in])))
    bad_sign=np.sign(quantize(a.phi,study.q)[a_set])!=np.sign(quantize(ref,study.q)[a_set])
    worst_sign_gap=float(np.max(np.abs(ref[a_set][bad_sign]))) if bad_sign.any() else 0.
    out.update(phi=a.phi.tolist(),signed_code=signed,unsigned_code=unsigned,signed_correct=signed==rstar,unsigned_correct=unsigned==ustar,
               tol01_correct=max(worst_rank_gap,worst_sign_gap)<=.01*study.scale,tol05_correct=max(worst_rank_gap,worst_sign_gap)<=.05*study.scale,
               worst_rank_gap=worst_rank_gap,worst_sign_gap=worst_sign_gap,linf=float(np.max(np.abs(delta))),l2=float(np.linalg.norm(delta)),
               unique_masks=a.unique_masks,predictor_rows=a.predictor_rows,reused_masks=a.reused_masks,skipped_masks=a.skipped_masks,
               active_fields=a.active_fields,design_rank=a.design_rank,library_warnings=a.warnings)
    if a.scores is not None: out.update(a.scores)
    return out


def pair_noise(values,ref,d):
    full=(1<<d)-1
    variance=[]; ma=0.
    for i,(s,t,w) in enumerate(_exhaustive_design(d)):
        g=(values[t]-values[s]+values[full^s]-values[full^t])/2
        ma=max(ma,abs(np.dot(g,w)-ref[i]))
        variance.append(float(np.dot((g-ref[i])**2,w)))
    if ma>2e-10: raise RuntimeError(f'antithetic mean vs exact reference mismatch: {ma}')
    return variance


def directories(out):
    (out/'cases').mkdir(parents=True,exist_ok=True)


def test_run(work,pilot,out,dataset,name,part,parts):
    dev,_=require_cal(work,pilot,out); directories(out)
    study=Study(work,dataset,name)
    test=study.cohort('test',acs_n=dev['acs_test_n'])
    full_study=Study(work,dataset,'boost') if name=='boost_probability' else study
    idx={c:i for i,c in enumerate(full_study.cohort('test',acs_n=dev['acs_test_n']))}
    start,stop=np.linspace(0,len(test),parts+1,dtype=int)[part:part+2]
    ids=test[start:stop]
    cases=[]; att=[]
    for n,(c,x) in enumerate(zip(ids,study.rows(ids)),1):
        ix=idx[c]
        (ref,base,foreground,cache),wall,cpu=elapsed(lambda:study.exact(x,offline=True))
        if not np.isfinite(ref).all() or abs(float(ref.sum())-(foreground-base))>2e-10:
            raise RuntimeError('held-out exact oracle failed finite/local-accuracy check')
        a=np.abs(ref[ranks(ref,study.q)])
        qv=np.abs(quantize(ref[ranks(ref,study.q)],study.q))
        signed,unsigned=display_codes(ref,study.q)
        variances=pair_noise(cache,ref,study.d) if dataset=='acs' else None
        cases.append(dict(dataset=dataset,model=name,case_index=ix,source_target=int(study.frame.loc[c,'y']),
                          baseline_score=base,foreground_score=foreground,predicted=int(foreground>=study.score.threshold),
                          exact_phi=ref.tolist(),exact_signed_code=signed,exact_unsigned_code=unsigned,
                          exact_gap=float(a[2]-a[3]),exact_third_magnitude=float(a[2]),
                          exact_margin=max(0.,float(min((a[2]-a[3])/2,a[2]))),
                          exact_rank_boundary_tie=bool(a[2]==a[3]),numerical_rank_boundary_tie=bool(qv[2]==qv[3]),
                          selected_exact_zero_count=int((a[:3]==0).sum()),selected_numerical_zero_count=int((qv[:3]==0).sum()),
                          exact_pred_distance=abs(float(foreground-study.score.threshold)),score_scale=study.scale,quantum=study.q,
                          cache_wall_ms=wall,cache_cpu_ms=cpu,pair_variance=variances))
        for p,m in schedules(name):
            for rep in range(dev['test_repeats']):
                seed=seed_for(dataset,name,c,m,p,rep,'test')
                att.append(attempt_row(study,x,ix,m,p,seed,rep,ref,cache))
        if n%20==0:
            print(dataset,name,'shard',part,'cases',n,'of',len(ids),flush=True)
    d=out/'cases'
    stub=f'{dataset}_{name}_{part:02d}-of-{parts:02d}'
    pd.DataFrame(cases).to_parquet(d/f'exact_{stub}.parquet',index=False)
    pd.DataFrame(att).to_parquet(d/f'attempts_{stub}.parquet',index=False)
    print(dataset,name,part,'wrote',len(att),'attempts',flush=True)


def timing_run(work,pilot,out,dataset,name):
    dev,_=require_cal(work,pilot,out); directories(out)
    study=Study(work,dataset,name)
    ids=study.cohort('test',acs_n=dev['acs_test_n'])
    full_study=Study(work,dataset,'boost') if name=='boost_probability' else study
    idx={c:i for i,c in enumerate(full_study.cohort('test',acs_n=dev['acs_test_n']))}
    times=sorted(ids,key=lambda i:(key(dataset,'test-timing',i),i))[:dev['timing_n']]
    requests=[]; exacts=[]; two=[]
    # Warm up the compiled path and allocations on development, not timed test requests.
    pilot_x=study.rows(study.cohort('pilot')[:1])[0]
    study.exact(pilot_x,offline=False)
    if study.score.trees is not None and name!='boost_probability': exact_tree(study.score,pilot_x,study.b)
    for p,m in schedules(name): run_attempt(study,pilot_x,m,p,key('warm-timing',dataset,name,m,p))
    for c,x in zip(times,study.rows(times)):
        ci=idx[c]
        (_,_,_,_),w,t=elapsed(lambda:study.exact(x,offline=False))
        exacts.append(dict(dataset=dataset,model=name,case_index=ci,method='grouped_leaf' if dataset=='german' else 'exhaustive',wall_ms=w,cpu_ms=t,
                           predictor_rows=None if dataset=='german' else ((1<<study.d)-1)*len(study.b)+1))
        if dataset=='acs' and study.score.trees is not None and name!='boost_probability':
            _,w,t=elapsed(lambda:exact_tree(study.score,x,study.b))
            exacts.append(dict(dataset=dataset,model=name,case_index=ci,method='grouped_leaf',wall_ms=w,cpu_ms=t,predictor_rows=None))
        # Hash-shuffle schedule within each case to avoid always timing one method immediately after exact.
        order=sorted(schedules(name), key=lambda pm:key('timing-method-order',dataset,name,ci,*pm))
        for p,m in order:
            seed=seed_for(dataset,name,c,m,p,DEDICATED,'test')
            (a,msg),w,t=elapsed(lambda:run_attempt(study,x,m,p,seed))
            row=dict(dataset=dataset,model=name,case_index=ci,pairs=p,method=m,rep=DEDICATED,booked_masks=booked(study.d,p),emitted=a is not None,
                     failure=msg,wall_ms=w,cpu_ms=t)
            if a is not None:
                s,u=display_codes(a.phi,study.q)
                row.update(signed_code=s,unsigned_code=u,unique_masks=a.unique_masks,predictor_rows=a.predictor_rows,reused_masks=a.reused_masks,
                           skipped_masks=a.skipped_masks,active_fields=a.active_fields)
            requests.append(row)
        for p,m in order:
            if m!='antithetic' or name=='boost_probability': continue
            def fn():
                answers=[run_attempt(study,x,m,p,seed_for(dataset,name,c,m,p,r,'test'))[0] for r in EVAL[:2]]
                a,b=answers
                return answers, a is not None and b is not None and display_codes(a.phi,study.q)[0]==display_codes(b.phi,study.q)[0]
            (answers,agree),w,t=elapsed(fn)
            got=[a for a in answers if a is not None]
            two.append(dict(dataset=dataset,model=name,case_index=ci,pairs=p,pair_booked_masks=2*booked(study.d,p),
                            pair_charged_unique_masks=sum(a.unique_masks for a in got),predictor_rows=sum(a.predictor_rows for a in got),
                            valid_runs=len(got),agreement_emitted=agree,wall_ms=w,cpu_ms=t))
    for stem,df in [('timing',requests),('exact_timing',exacts),('two_timing',two)]:
        if df: pd.DataFrame(df).to_parquet(out/'cases'/f'{stem}_{dataset}_{name}.parquet',index=False)
    print(dataset,name,'timing complete',len(times),flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['calibrate','test','timing']); p.add_argument('--work',type=Path,default=Path('work'))
    p.add_argument('--pilot',type=Path,default=Path('work/pilot')); p.add_argument('--out',type=Path,default=Path('work/results'))
    p.add_argument('--dataset'); p.add_argument('--model'); p.add_argument('--part',type=int,default=0); p.add_argument('--parts',type=int,default=1)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.stage=='calibrate': calibration(a.work,a.pilot,a.out)
        else:
            if (a.dataset,a.model) not in matrix() or not 0<=a.part<a.parts: p.error('invalid cell or part')
            if a.stage=='test': test_run(a.work,a.pilot,a.out,a.dataset,a.model,a.part,a.parts)
            else: timing_run(a.work,a.pilot,a.out,a.dataset,a.model)

if __name__=='__main__': main()
