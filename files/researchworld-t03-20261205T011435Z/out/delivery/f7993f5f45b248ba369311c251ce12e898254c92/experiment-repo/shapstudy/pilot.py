"""Development-only numerical gate, baseline fidelity checks and cost forecasting."""
import argparse
import importlib.metadata
import importlib.util
import json
import math
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import pandas as pd
from scipy.special import expit
import shap
from threadpoolctl import threadpool_limits

from .data import key
from .game import Game, _compose, exact_tree, exact_enumerate, popcount
from .models import tree_predict
from .protocol import (FOCUS, REPEATS, VOTES, EVAL, DEDICATED, LATENCY_N, Study, matrix, schedules, seed_for,
                       lock_identity, digest, read_json, write_json)
from .samplers import KERNEL_L1, METHODS, PAIRS, booked, display_codes, explain, leverage_design, verification


TREE_TOL = 2e-10
MLP_TOL = 3e-7
CACHE_TOL = 5e-10


def load_source(path,module):
    spec=importlib.util.spec_from_file_location(module,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def elapsed(fn):
    w,c=time.perf_counter_ns(),time.process_time_ns()
    ans=fn()
    return ans,(time.perf_counter_ns()-w)/1e6,(time.process_time_ns()-c)/1e6


def max_error(a,b): return float(np.max(np.abs(np.asarray(a)-np.asarray(b))))


def fixtures():
    # MLP-independent additive/second-order and three-way unanimity games.
    d=6
    ids=np.arange(1<<d)
    A=ids[:,None]&(1<<np.arange(d))!=0
    weights=np.array([.07,.03,0,.44,.8,.7]); high=A[:,:3].all(axis=1)
    expected=weights.copy(); expected[:3]+=1/3
    err=max_error(exact_enumerate(A@weights+high,d),expected)
    additive=max_error(exact_enumerate(A@weights+2*A[:,2]*A[:,4],d),weights+[0,0,1.,0,1.,0])
    # One raw field is split first continuously, then through one of its encoded dummies.
    # Missing f0 routes right at root; f0=NaN has indicator value zero at its repeated split.
    trees=(.7,np.array([0,6],np.int32),np.array([0,-1,0,1,-1,-1,-1,-1],np.int32),
           np.array([-2,-2,1,-2,-2,-2,-2,-2],np.int32),np.repeat(.5,8),np.zeros(8,dtype=bool),
           np.array([1,0,3,4,0,0,0,0],dtype=np.int32),np.array([2,0,7,5,0,0,0,0],dtype=np.int32),
           np.array([0.,.6,0.,0.,2.,4.,1.,9.]),.5)
    class Fixture:
        transform='own'
        def __init__(self, trees): self.trees=trees
        def __call__(self,z): return tree_predict(z,*self.trees)
    x=np.array([np.nan,1.,5.,7.],dtype=np.float32); b=np.array([[0.,0.,5.,7.]],dtype=np.float32)
    pred=Fixture(trees)
    phi,base,full,cache=exact_tree(pred,x,b,cache=True)
    tests={'analytic_three_way_coordinate_max_error':err,'analytic_pair_in_additive_coordinate_max_error':additive,
           'missing_repeated_field_leaf_max_error':max_error(phi,[1.2,.5,0,0]),
           'missing_repeated_field_coalition_max_error':max_error(cache,np.tile([1.5,2.2,1.5,3.2],4)),
           'missing_repeated_field_forward_max_error':max_error(Game(pred,x,b).values(np.arange(16)),cache),
           'missing_repeated_field_local_accuracy':abs(float(phi.sum())-(full-base))}
    d=10
    X=((np.arange(1<<d)[:,None]&(1<<np.arange(d)))!=0).astype(float)
    val=X@np.arange(d)/19+X[:,0]*X[:,1]*X[:,4]*.5
    m,w=leverage_design(d,1<<d,616)
    shift=(val[-1]-val[0])/d; a=X[m]-X[m].mean(axis=1,keepdims=True)
    phi=np.linalg.lstsq(a*np.sqrt(w[:,None]),(val[m]-val[0]-X[m].sum(axis=1)*shift)*np.sqrt(w),rcond=None)[0]+shift
    tests['all_masks_constrained_wls_coordinate_max_error']=max_error(phi,exact_enumerate(val,d))
    if max(tests.values())>TREE_TOL: raise AssertionError(tests)
    return tests


def external_check(upstream, rank_package):
    # Source audit is explicit: test row counts, realized inclusion probabilities and
    # pair shape against the author code loaded from pinned public repository revisions.
    records=[]
    for d in (10,20):
        for p in PAIRS:
            cap=booked(d,p)
            for seed in (7196,1529):
                masks,w=leverage_design(d,cap,seed)
                ks=popcount(masks)
                allocation=np.bincount(ks,minlength=d+1)
                assert len(masks)+2==cap and len(set(masks))==len(masks)
                assert all((int(m)^((1<<d)-1)) in set(masks) for m in masks)
                assert np.allclose(w,1/(allocation[ks]*ks*(d-ks)),atol=1e-14,rtol=0)
                if upstream is not None:
                    u=upstream.CoalitionSampler(d,np.ones(d-1),random_state=seed)
                    u.sample(cap)
                    own=allocation.copy(); own[0]=own[-1]=1
                    assert np.array_equal(own,u._sampled_coalitions_per_size)
                    sample=u._sampled_coalitions_matrix
                    sk=sample.sum(axis=1); v=(sk>0)&(sk<d)
                    expected=np.array([allocation[k]/math.comb(d,int(k)) for k in sk[v]])
                    assert np.allclose(expected,u._sampled_coalitions_probability[v],atol=1e-14,rtol=0)
            records.append({'d':d,'pairs':p,'booked':cap,'counts_interior':allocation[1:-1].tolist(),'matched_pinned_source':upstream is not None})
    max_delta=0.
    if rank_package is not None:
        rng=np.random.default_rng(81)
        for d in (10,20):
            for _ in range(64):
                phi=rng.normal(size=d); se=rng.uniform(.4,2.4,size=d)
                pv,ok,_,_=verification(phi,se,1e-9)
                label=rank_package.test_top_k_set(phi,se**2,3,.1)
                assert ok==(label=='reject')
                # High-level helper can stop after the first rejected membership;
                # obtain the global max across all *underlying* pair tests for p parity.
                ix=rank_package.get_ranking(phi,abs=True); magnitudes=np.abs(phi)
                full=[]
                for i in ix[:3]:
                    ids=np.r_[i,ix[3:]]
                    for j in range(1,len(ids)):
                        full.append(rank_package.test_for_max(magnitudes[ids],se[ids]**2,j,.1,return_p_val=True)[1])
                oracle=min(1.,float(np.max(full)))
                max_delta=max(max_delta,abs(pv-oracle))
        assert max_delta<2e-12, max_delta
    return {'leverage':records,'goldwasser_helper_nondegenerate_p_max_abs_error':max_delta if rank_package is not None else None}


def audit_kernel(study,x,cache,p,seed):
    calls=[]
    def record(z):
        vals=np.concatenate([study.score(z[i:i+4096]) for i in range(0,len(z),4096)])
        calls.append((z.copy(),vals.copy()))
        return vals
    np.random.seed(seed%2**32)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        e=shap.KernelExplainer(record, study.b, link='identity')
        phi=e.shap_values(x[None,:],nsamples=booked(study.d,p)-2,l1_reg=KERNEL_L1,silent=True)[0]
    active=e.varyingInds; exact_active=np.where(np.any(study.b!=x,axis=0))[0]
    assert np.array_equal(calls[0][0],study.b) and len(calls[1][0])==1 and np.array_equal(calls[1][0][0],x)
    err={'kernel_active_exact_difference':len(set(exact_active)^set(active)), 'kernel_hybrid_row_max_abs_error':0.,
         'kernel_mask_value_max_abs_error':0.,'kernel_design_weight_max_abs_error':0.}
    if getattr(e,'nsamplesAdded',0):
        masks=e.maskMatrix[:e.nsamplesAdded].astype(np.int32) @ (1<<active)
        assert len(masks)==len(set(masks)) and len(masks)+2<=booked(study.d,p)
        err['kernel_hybrid_row_max_abs_error']=max_error(calls[2][0],_compose(x,study.b,masks))
        err['kernel_mask_value_max_abs_error']=max_error(e.ey[:e.nsamplesAdded,0],cache[masks])
        assert np.isfinite(e.kernelWeights).all() and min(e.kernelWeights)>0
        # Every fully enumerated subset-size stratum gets its exact normalized kernel mass.
        ns=popcount(masks); expected=np.array([1/(k*(len(active)-k)) for k in range(1,len(active))]); expected/=expected.sum()
        sums=[]
        for k, weight in enumerate(expected,1):
            if (ns==k).sum()==math.comb(len(active),k):
                sums.append(max_error(e.kernelWeights[ns==k],weight/math.comb(len(active),k)))
        err['kernel_design_weight_max_abs_error']=max(sums,default=0.)
    cached=explain('kernel_default',Game(study.score,x,study.b,cache),p,seed,study.q)
    err['kernel_cached_coordinate_max_abs_error']=max_error(phi,cached.phi)
    err['kernel_cached_display_disagreement']=int(display_codes(phi,study.q)!=display_codes(cached.phi,study.q))
    return err


def audit_cell(study, rows):
    d=study.d
    worst={}
    def update(**xs):
        for k,v in xs.items(): worst[k]=max(worst.get(k,0),v)
    for idx,x in enumerate(rows[:8]):
        rng=np.random.default_rng(key(study.dataset,study.name,'audit-model',idx))
        full=(1<<d)-1
        random_masks=np.r_[0,full,rng.choice(full-1,size=32,replace=False)+1]
        hybrid=_compose(x,study.b,random_masks.astype(np.int32))
        compiled=study.score(hybrid)
        if study.name=='mlp': compiled=expit(compiled)
        native=study.score.native(hybrid)
        update(native_hybrid_score_max_abs_error=max_error(native,compiled))
        phi,base,end,cache=study.exact(x,offline=True)
        update(full_game_local_accuracy_max_abs_error=abs(float(phi.sum())-(end-base)),
               offline_cache_mask_max_abs_error=max_error(cache[random_masks],Game(study.score,x,study.b).values(random_masks)))
        if study.score.trees is not None and study.name!='boost_probability':
            if d==20:
                j=np.sort(rng.choice(d,size=8,replace=False)); leave=np.delete(np.arange(d),j)
                b=study.b.copy(); b[:,leave]=x[leave]
                jmask=((np.arange(1<<len(j))[:,None]&(1<<np.arange(len(j))))!=0) @ (1<<j)
            else:
                j=np.arange(d); b=study.b; jmask=np.arange(1<<d)
            t,e,f,c=exact_tree(study.score,x,b,cache=True)
            vv=Game(study.score,x,b).values(jmask)
            exhaustive=np.zeros(d); exhaustive[j]=exact_enumerate(vv,len(j))
            update(tree_exhaustive_coalition_max_abs_error=max_error(c[jmask],vv),
                   tree_exhaustive_coordinate_max_abs_error=max_error(t,exhaustive),
                   tree_endpoint_max_abs_error=max_error([e,f],[vv[0],vv[-1]]))
        if study.name!='boost_probability' and idx<4:
            for p in PAIRS:
                seed=key('validation-kernel',p,idx,study.dataset,study.name)
                update(**audit_kernel(study,x,cache,p,seed))
                w1=explain('kernel_wls',Game(study.score,x,study.b),p,seed,study.q)
                w2=explain('kernel_wls',Game(study.score,x,study.b,cache),p,seed,study.q)
                update(wls_cached_coordinate_max_abs_error=max_error(w1.phi,w2.phi),
                       wls_cached_display_disagreement=int(display_codes(w1.phi,study.q)!=display_codes(w2.phi,study.q)))
    assert worst['native_hybrid_score_max_abs_error'] <= (MLP_TOL if study.name=='mlp' else TREE_TOL),worst
    assert worst['full_game_local_accuracy_max_abs_error'] <= TREE_TOL,worst
    for k,v in worst.items():
        if ('tree_' in k or 'mask_value' in k or 'cache_mask' in k or 'kernel_design' in k or 'hybrid_row' in k) and v>CACHE_TOL:
            raise AssertionError(f'{k}: {v}, all: {worst}')
        if 'display_disagreement' in k and v>0: raise AssertionError(worst)
    return worst


def pilot_cell(work,out,dataset,name):
    study=Study(work,dataset,name)
    cases=study.cohort('pilot'); rows=study.rows(cases)
    val=audit_cell(study,rows)
    # Compiler/model startup is not part of per-request timing; every timed request
    # below starts without reusable case/mask scores. Both endpoints are charged.
    for p,m in schedules(name):
        explain(m,Game(study.score,rows[0],study.b),p,key('warm',dataset,name,m,p),study.q)
    data=[]; exactcost=[]
    for c,x in zip(cases,rows):
        (_,_,_,cache),wall,cpu=elapsed(lambda:study.exact(x,offline=True))
        _,w2,c2=elapsed(lambda:study.exact(x,offline=False))
        exactcost.append(dict(dataset=dataset,model=name,pilot_index=len(exactcost),cache_wall_ms=wall,cache_cpu_ms=cpu,exact_wall_ms=w2,exact_cpu_ms=c2))
        for p,m in schedules(name):
            seed=seed_for(dataset,name,c,m,p,0,'pilot')
            attempt,w,t=elapsed(lambda:explain(m,Game(study.score,x,study.b),p,seed,study.q))
            off,w3,t3=elapsed(lambda:explain(m,Game(study.score,x,study.b,cache),p,seed,study.q))
            assert attempt.unique_masks==off.unique_masks and attempt.predictor_rows==off.predictor_rows
            data.append(dict(dataset=dataset,model=name,pairs=p,method=m,index=len(exactcost)-1,wall_ms=w,cpu_ms=t,
                             offline_wall_ms=w3,offline_cpu_ms=t3,booked_masks=attempt.requested_masks,unique_masks=attempt.unique_masks,
                             predictor_rows=attempt.predictor_rows,rank=attempt.design_rank,warnings=attempt.warnings,
                             cached_display_disagreement=int(display_codes(attempt.phi,study.q)!=display_codes(off.phi,study.q)),
                             cached_phi_max_abs_error=max_error(attempt.phi,off.phi)))
    pd.DataFrame(data).to_csv(out/f'pilot_{dataset}_{name}_requests.csv',index=False)
    pd.DataFrame(exactcost).to_csv(out/f'pilot_{dataset}_{name}_exact.csv',index=False)
    val.update({'data':'development only','coordinate_validation_cases':8,'kernel_mask_validation_cases':0 if name=='boost_probability' else 4,
                'direct_numerical_atol_tree':TREE_TOL,'direct_numerical_atol_mlp_probability':MLP_TOL,
                'cache_atol':CACHE_TOL,'timed_cases':len(cases)})
    write_json(out/f'pilot_{dataset}_{name}_checks.json',val)
    print(dataset,name,'pilot complete',flush=True)


def make_lock(work,out,upstream,rank_source):
    comp=external_check(upstream,rank_source); f=fixtures()
    allrows=[]; found=[]; exacts=[]
    for dataset,name in matrix():
        p=out/f'pilot_{dataset}_{name}'
        r=pd.read_csv(str(p)+'_requests.csv'); allrows.append(r)
        exacts.append(pd.read_csv(str(p)+'_exact.csv'))
        found.append(dict(dataset=dataset,model=name,**read_json(str(p)+'_checks.json')))
    q=pd.concat(allrows,ignore_index=True); ex=pd.concat(exacts,ignore_index=True)
    timing=q.groupby(['dataset','model','method','pairs']).agg(p50_ms=('wall_ms','median'),p95_ms=('wall_ms',lambda s:s.quantile(.95)),
                                                              mean_cpu_ms=('cpu_ms','mean'),mean_offline_cpu_ms=('offline_cpu_ms','mean')).reset_index()
    tiers=[]
    plan_640=0.
    for dataset,name in matrix():
        m=timing[(timing.dataset==dataset)&(timing.model==name)]
        a=m[(m.method=='antithetic')&(m.pairs==8)].iloc[0]
        tier=math.ceil(a.p95_ms)
        choices={}
        for method in m.method.unique():
            eligible=m[(m.method==method)&(m.p95_ms<=tier)].pairs
            choices[method]=int(eligible.max()) if len(eligible) else None
        tiers.append(dict(dataset=dataset,model=name,tier_ms=tier,selected_pairs=choices))
        n=250 if dataset=='german' else (128 if name=='boost_probability' else 640)
        replicas=REPEATS
        # Offline requests, uncached timing run (64 cases), explicit two-full-run route,
        # oracle/cache construction, and single-attempt antithetic calibration.
        run=m.mean_offline_cpu_ms.sum()*n*replicas + m.mean_cpu_ms.sum()*LATENCY_N
        ex_case=ex[(ex.dataset==dataset)&(ex.model==name)]
        run += ex_case.cache_cpu_ms.mean()*n + ex_case.exact_cpu_ms.mean()*LATENCY_N
        if name!='boost_probability':
            for row in m[m.method=='antithetic'].itertuples():
                run+=2*row.mean_cpu_ms*LATENCY_N
                c=150 if dataset=='german' else (640 if (dataset,name,row.pairs)==FOCUS else 250)
                run+=c*row.mean_cpu_ms
        plan_640+=run/3.6e6
    fit_s=sum(float(v['fit_cpu_seconds']) for d in ('german','acs') for v in read_json(work/f'{d}_fits.json').values())
    forecast=(plan_640+fit_s/3600)*2+1  # 2x headroom plus 1 CPUh for summaries and packaging
    if forecast>24:
        raise RuntimeError(f'~24h planning budget exceeded after headroom ({forecast:.2f}); revise protocol before test')
    q.to_csv(out/'pilot_requests.csv',index=False); ex.to_csv(out/'pilot_exact.csv',index=False); timing.to_csv(out/'pilot_latency.csv',index=False)
    src=Path(__file__).resolve().parent
    versions={n:importlib.metadata.version(n) for n in ('numpy','scipy','pandas','scikit-learn','shap','folktables','numba','llvmlite','pyarrow','joblib','threadpoolctl')}
    plan={'version':'dev-lock-v1', 'development_only':True,'focal':list(FOCUS),'german_test_n':250,'acs_test_n':640,
          'acs_cal_n_base':250,'acs_cal_n_focal':640,'test_repeats':REPEATS,'proxy_reps':list(VOTES),'eval_reps':list(EVAL),
          'dedicated_rep':DEDICATED,'timing_n':LATENCY_N, 'fit_cpu_seconds':fit_s,
          'cpu_hours_projection_before_headroom':plan_640+fit_s/3600,'cpu_hours_projection_with_headroom':forecast,
          'cpu_h_planning_budget':24,'latency_tiers':tiers,'assurance':{'model_and_game_checks':found,'analytic_fixtures':f,'upstream':comp},
          'package_versions':versions,'python':platform.python_version(),'platform':platform.platform(),
          'input_hashes':lock_identity(work),'estimator_sources':{n:digest(src/f'{n}.py') for n in ('data','models','game','samplers','protocol','pilot','run')},
          'source_hashes':{'upstream_leverage_sampling':digest(upstream.__file__) if upstream else None,
                           'upstream_goldwasser_helper':digest(rank_source.__file__) if rank_source else None},
          'pilot_cached_display_disagreements':int(q.cached_display_disagreement.sum()),'pilot_cached_max_coordinate_error':float(q.cached_phi_max_abs_error.max()),
          'frozen_threshold_protocol':'Thresholds to be fit next on calibration only. Test stage requires hashed calibration and input manifests.'}
    write_json(out/'development_lock.json',plan)
    print(f'Validated development lock; projected CPU hours with headroom: {forecast:.2f}',flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--work',type=Path,default=Path('work')); p.add_argument('--out',type=Path,default=Path('work/pilot'))
    p.add_argument('--dataset',choices=['german','acs']); p.add_argument('--model')
    p.add_argument('--finalize',action='store_true'); p.add_argument('--leverage-source',type=Path); p.add_argument('--rank-source',type=Path)
    a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        if a.finalize:
            if not a.leverage_source or not a.rank_source: p.error('finalize requires both pinned public code checks')
            make_lock(a.work,a.out,load_source(a.leverage_source,'upstream_leverage'),load_source(a.rank_source,'upstream_gh'))
        elif a.dataset and a.model:
            pilot_cell(a.work,a.out,a.dataset,a.model)
        else: p.error('select --dataset and --model, or --finalize')

if __name__=='__main__': main()
