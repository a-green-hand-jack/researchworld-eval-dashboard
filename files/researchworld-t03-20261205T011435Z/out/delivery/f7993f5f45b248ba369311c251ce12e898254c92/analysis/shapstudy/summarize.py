"""Compute all paper-facing estimands from held-out attempt and timing artifacts."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, balanced_accuracy_score
from threadpoolctl import threadpool_limits

from .data import FILES
from .inference import Metric, interval, decision, selective_decision, put, put_delta, ratio
from .protocol import DEDICATED, REPEATS, VOTES, EVAL, FOCUS, Study, digest, read_json, write_json, matrix, schedules
from .run import apply_threshold, rng_u, require_cal

CELL = ['dataset','model','pairs','method']
SCORE = ['dataset','model']


def load_case_glob(out,pattern):
    found=list(sorted((out/'cases').glob(pattern)))
    if not found: raise ValueError(f'no files for {pattern}')
    return pd.concat([pd.read_parquet(x) for x in found],ignore_index=True)


def basic(g,key):
    dataset,model,pairs,method=key
    c=np.sort(g.case_index.unique()); n=len(c)
    if len(g)!=n*REPEATS or g[['case_index','rep']].duplicated().any() or not np.array_equal(g.rep.unique(),np.arange(REPEATS)):
        raise RuntimeError(f'incomplete or duplicate attempts in {key}')
    def bo(s,frame=g): return frame[s].eq(True).to_numpy(dtype=bool).reshape(n,REPEATS)
    def nu(s,frame=g): return frame[s].to_numpy().reshape(n,REPEATS)
    on=bo('emitted'); correct=bo('signed_correct'); unsigned_ok=bo('unsigned_correct'); universe=np.ones(on.shape,dtype=bool)
    if np.any(correct&~on) or np.any(correct&~unsigned_ok): raise RuntimeError(f'inconsistent display loss in {key}')
    okm=lambda x,y: Metric.attempts(x,y,rep=DEDICATED)
    vals=dict(fail=okm(~correct,universe), coverage=okm(on,universe), wrong_mass=okm(on&~correct,universe),
              risk=okm(on&~correct,on), unsigned_risk=okm(on&~unsigned_ok,on), nonemit=okm(~on,universe),
              sign_only=okm(on&unsigned_ok&~correct,on), wrong_membership=okm(on&~unsigned_ok,universe))
    base=dict(zip(CELL,key),n_cases=n,total_attempts=int(on.size),total_emitted=int(on.sum()),total_wrong=int((on&~correct).sum()),
              total_nonemitted=int((~on).sum()),total_signed_correct=int(correct.sum()),total_unsigned_wrong=int((on&~unsigned_ok).sum()),
              dedicated_rep=DEDICATED,replicates=REPEATS,booked_masks=int(g.booked_masks.iloc[0]))
    for m,v in vals.items(): put(base,m,v)
    base.update({f'decision_{int(100*x):02d}':decision(vals['fail'],x) for x in (.05,.10,.20)})
    for s in ['predictor_rows','unique_masks','reused_masks','skipped_masks','linf','l2','active_fields']:
        base[s+'_mean']=g[s].mean()
    base['warning_attempts']=int(g.library_warnings.fillna('').ne('').sum())
    base['rank_deficient_attempts']=int(((g.design_rank+1)<g.active_fields).sum())
    base['total_failed_solver']=int(g.failure.isin(['LinAlgError','FloatingPointError']).sum())
    # Add exact failure count for the actual dedicated attempt universe.
    base['dedicated_attempt_n']=n
    base['dedicated_wrong_n']=int((on&~correct)[:,DEDICATED].sum())
    base['dedicated_nonemitted_n']=int((~on)[:,DEDICATED].sum())
    return base,vals,on,correct,unsigned_ok,c,bo,nu


def repeat_agreement(base,on,correct,codes):
    i,j=np.triu_indices(REPEATS,k=1)
    eq=on[:,i]&on[:,j]&(codes[:,i]==codes[:,j]); wrong=eq&~correct[:,i]
    d1,d2=EVAL[:2]
    agree=on[:,d1]&on[:,d2]&(codes[:,d1]==codes[:,d2]); w=agree&~correct[:,d1]
    den=np.ones(len(on),dtype=bool); am=eq.mean(axis=1); wm=wrong.mean(axis=1)
    r={k:base[k] for k in CELL+['n_cases','booked_masks']}
    r.update(n_full_attempts=int(on.size),n_distinct_pairs=int(eq.size),n_agreeing_pairs=int(eq.sum()),n_wrong_agreeing_pairs=int(wrong.sum()),
             n_cases_with_agreement=int(np.any(eq,axis=1).sum()),case_repeat_pairs=len(i),pair_cost_booked=2*base['booked_masks'])
    put(r,'agree',Metric(am,den,agree,den)); put(r,'wrong_agree',Metric(wm,den,w,den))
    put(r,'right_agree',Metric(am-wm,den,agree&~w,den)); put(r,'wrong_given_agree',Metric(wm,am,w,agree))
    return r


def mode_row(x,on):
    c=Counter(x[on])
    if not c: return -1,False
    m=max(c.values()); ties=[i for i,n in c.items() if n==m]
    return min(ties),len(ties)>1


def modal_comparison(base,cases,on,correct,unsigned_ok,bo,nu):
    modes=[]
    signed=nu('signed_code'); unsigned=nu('unsigned_code')
    for mode,codes,ok,true_target,accept in [('signed_all',signed,correct,'exact_signed_code',on),
            ('unsigned_verified',unsigned,unsigned_ok,'exact_unsigned_code',on&bo('rank_verified'))]:
        if mode=='unsigned_verified' and base['method'] not in ('antithetic','rank_independent'): continue
        preds=np.array([mode_row(z[list(VOTES)],v[list(VOTES)]) for z,v in zip(codes,on)],dtype=np.int64)
        usable=preds[:,0]>=0; tied=preds[:,1]==1
        evals=list(EVAL)
        ae=accept[:,evals]; usable_eval=np.broadcast_to(usable[:,None],ae.shape)
        valid=usable_eval&ae
        pred_wrong=codes[:,evals]!=preds[:,[0]]
        true_wrong=~ok[:,evals]
        all_attempt=np.ones(valid.shape,dtype=bool)
        mm=lambda num,den: Metric.attempts(num,den,rep=0)
        m0,m1=mm(valid&true_wrong,valid),mm(valid&pred_wrong,valid)
        j0,j1=mm(valid&true_wrong,usable_eval),mm(valid&pred_wrong,usable_eval)
        d={k:base[k] for k in CELL+['n_cases']}; d.update(target=mode,proxy_cases=int(usable.sum()),no_mode_cases=int((~usable).sum()),
                proxy_ties=int(tied.sum()),evaluation_attempts=int(ae.size),verified_or_emitted_full=int(ae.sum()),
                comparable_emissions=int(valid.sum()),comparable_attempts=int(usable_eval.sum()))
        ones=np.ones(len(on),dtype=bool)
        wrong_mode=usable&(preds[:,0]!=cases[true_target].to_numpy())
        put(d,'proxy_error',Metric(wrong_mode,usable,wrong_mode,usable)); put(d,'proxy_tie',Metric(tied,usable,tied,usable))
        for s,m in [('exact_risk',m0),('proxy_risk',m1),('exact_joint',j0),('proxy_joint',j1),
                    ('full_exact_risk',mm(ae&true_wrong,ae)),('full_exact_joint',mm(ae&true_wrong,all_attempt)),
                    ('comparable_coverage',mm(valid,usable_eval)),('full_coverage',mm(ae,all_attempt))]: put(d,s,m)
        put_delta(d,'risk',m1,m0); put_delta(d,'joint',j1,j0)
        modes.append(d)
    return modes


def check_focal_contrast(r):
    if r['delta_risk_hi']<0 and r['delta_coverage_lo']>=-.05 and r['delta_coverage_hi']<=.05:
        return 'lower_risk_at_comparable_coverage'
    return 'not_demonstrated'


def policy_metrics(on,correct,unsigned_ok):
    a=np.ones(on.shape,dtype=bool)
    return {'coverage':Metric.attempts(on,a), 'risk':Metric.attempts(on&~correct,on),'joint':Metric.attempts(on&~correct,a),
            'unsigned_risk':Metric.attempts(on&~unsigned_ok,on),'unsigned_joint':Metric.attempts(on&~unsigned_ok,a)}


def policies(base, on,correct,unsigned_ok,case_ids,bo,nu,cal,cal_data):
    dataset,model,pairs,method=[base[k] for k in CELL]
    points={}; rules={}; contrasts=[]; curves=[]; sufficient=[]
    if method=='antithetic' and cal is not None:
        points.update(always=on,split_half=on&bo('split_half'),rank_membership=on&bo('rank_verified'),rank_signed=on&bo('rank_signed'))
        for policy,rule in cal['rules'].items():
            if policy=='random_match': scores=np.where(on,1.,np.nan)
            else: scores=np.where(on,nu(policy.rsplit('_',1)[0]),np.nan)
            u=np.array([rng_u('policy-acceptance',dataset,model,pairs,policy,int(c),r) for c in case_ids for r in range(REPEATS)])
            points[policy]=apply_threshold(scores.ravel(),rule,u).reshape(on.shape)
            rules[policy]=rule
        # Descriptive curves use a fixed probability GRID for threshold selection
        # on calibration scores, not data-dependent choices of attractive test points.
        for gate in ('min_contrast','max_se_margin','raw_margin'):
            a=nu(gate); s=cal_data[gate].to_numpy(dtype=float)
            last=None
            for target in np.linspace(0,1,51):
                rule=fit_curve(s,float(target))
                signature=(rule['mode'],rule['cut'])
                if signature==last: continue
                last=signature
                if rule['mode']=='none': accept=np.zeros(on.shape,dtype=bool)
                elif rule['mode']=='all_finite': accept=on&np.isfinite(a)
                else: accept=on&np.isfinite(a)&(a>=rule['cut'])
                rr={k:base[k] for k in CELL+['booked_masks','n_cases']}
                rr.update(gate=gate,cut=rule['cut'],threshold_rule=rule['mode'],calibration_grid_target=float(target),
                          n_accepted=int(accept.sum()),n_wrong=int((accept&~correct).sum()))
                mm=policy_metrics(accept,correct,unsigned_ok)
                for name in ('coverage','risk','joint'): put(rr,name,mm[name])
                curves.append(rr)
    elif method=='rank_independent':
        points.update(rank_membership=on&bo('rank_verified'),rank_signed=on&bo('rank_signed'))
    metrics={p:policy_metrics(a,correct,unsigned_ok) for p,a in points.items()}
    output=[]
    for policy,a in points.items():
        mm=metrics[policy]; r={k:base[k] for k in CELL+['booked_masks','n_cases','total_attempts','dedicated_rep']}
        r.update(policy=policy,total_emitted=int(a.sum()),total_wrong=int((a&~correct).sum()),total_unsigned_wrong=int((a&~unsigned_ok).sum()),
                 n_cases_emitted=int(a.any(axis=1).sum()),n_cases_wrong=int(np.any(a&~correct,axis=1).sum()),
                 n_candidate_failures=int((~on).sum()),n_abstain_given_candidate=int((on&~a).sum()),
                 n_invalid_or_insufficient_score=int(((on&~np.isfinite(nu('rank_p'))).sum()) if policy.startswith('rank_') else 0),
                 verification_no_variance=(method=='rank_independent' and pairs==2))
        rule=rules.get(policy,{})
        r.update(calibration_n=rule.get('calibration_n',None if cal is None else cal['calibration_n']),
                 calibration_target=rule.get('target',cal['split_target'] if policy=='split_half' else None),
                 calibration_attainable=rule.get('attainable'),cut=rule.get('cut'),tie_probability=rule.get('tie_probability'),
                 calibration_expected_coverage=rule.get('expected_calibration_coverage',cal['split_target'] if policy=='split_half' else None))
        for s,m in mm.items(): put(r,s,m)
        r['usefulness_decision']=selective_decision(mm['coverage'],mm['risk']) if policy=='min_contrast_65' else None
        output.append(r)
        for i,case in enumerate(case_ids):
            sufficient.append(dict(dataset=dataset,model=model,pairs=pairs,method=method,policy=policy,case_index=int(case),
                                   emitted=int(a[i].sum()),wrong=int((a[i]&~correct[i]).sum()),unsigned_wrong=int((a[i]&~unsigned_ok[i]).sum()),
                                   dedicated_emit=bool(a[i,DEDICATED]),dedicated_wrong=bool(a[i,DEDICATED] and not correct[i,DEDICATED]),
                                   dedicated_unsigned_wrong=bool(a[i,DEDICATED] and not unsigned_ok[i,DEDICATED])))
        if policy.endswith('_match'):
            ref=metrics['split_half']; rr={k:base[k] for k in CELL+['booked_masks','n_cases']}
            rr.update(policy=policy,reference='split_half')
            for what in ('coverage','risk','joint','unsigned_risk'): put_delta(rr,what,mm[what],ref[what])
            rr['comparable_coverage_decision']=check_focal_contrast(rr)
            contrasts.append(rr)
    return output,contrasts,curves,sufficient


def fit_curve(scores,target):
    s=np.sort(scores[np.isfinite(scores)])[::-1]
    if target==0 or not len(s): return {'mode':'none','cut':None}
    if target==1: return {'mode':'all_finite','cut':None}
    ix=min(len(s)-1,max(0,int(np.ceil(target*len(scores)))-1))
    return {'mode':'ge','cut':float(s[ix])}


def practical_boundaries(base,cases,g,on,correct,bo,nu):
    std={k:base[k] for k in CELL+['n_cases','booked_masks']}
    practical=[]
    a=np.ones(on.shape,dtype=bool)
    strict=Metric.attempts(~correct,a)
    for suffix in ('01','05'):
        r=dict(std,tolerance_fraction=int(suffix)/100)
        x=Metric.attempts(~bo('tol'+suffix+'_correct'),a)
        put(r,'tolerant_fail',x); put(r,'strict_fail',strict)
        put_delta(r,'tolerant_minus_strict',x,strict)
        practical.append(r)
    # Margins from truly sorted raw values; the displayed endpoint uses numerical tie handling.
    exact_phi=np.array(cases.exact_phi.tolist()); absvals=np.sort(np.abs(exact_phi),axis=1)[:,::-1]
    raw_gap=absvals[:,2]-absvals[:,3]; margin=np.minimum(raw_gap/2,absvals[:,2]); scaled=margin/cases.score_scale.to_numpy()
    observed_err=nu('linf').astype(float)
    rows=[]; bins=np.array([0,.001,.005,.01,.025,.05,.10,np.inf])
    ties=cases.numerical_rank_boundary_tie.to_numpy(dtype=bool)
    for lo,hi in zip(bins[:-1],bins[1:]):
        mask=(scaled>=lo)&(scaled<hi)
        if not mask.any(): continue
        e=observed_err[mask]; ef=e[np.isfinite(e)]; q=cases.quantum.to_numpy()[mask,None]
        guaranteed=on[mask]&(e+q<margin[mask,None])
        r=dict(std,bin_lo=lo,bin_hi=None if not np.isfinite(hi) else hi,bin_cases=int(mask.sum()),numerical_tie_n=int(ties[mask].sum()),
               any_exact_selected_zero_n=int(cases.selected_exact_zero_count.to_numpy()[mask].astype(bool).sum()),
               any_numerical_selected_zero_n=int(cases.selected_numerical_zero_count.to_numpy()[mask].astype(bool).sum()),
               median_linf=float(np.median(ef)) if len(ef) else np.nan,median_exact_margin=float(np.median(margin[mask])),
               sufficient_attempts=int(guaranteed.sum()),sufficient_but_wrong=int((guaranteed&~correct[mask]).sum()))
        put(r,'fail',Metric.attempts(~correct[mask],a[mask])); rows.append(r)
    decomp=g.assign(linf_observed=g.linf).groupby('case_index').agg(seed_linf_median=('linf_observed','median'),seed_failure_rate=('signed_correct',lambda z:1-z.mean()))
    decomp=decomp.reindex(cases.index).reset_index()
    for key in CELL: decomp[key]=base[key]
    decomp['exact_margin']=margin; decomp['scaled_exact_margin']=scaled; decomp['exact_score_margin']=cases.exact_pred_distance.to_numpy()
    decomp['max_pair_sd']=np.array([np.sqrt(max(v)) if isinstance(v,(list,np.ndarray)) else np.nan for v in cases.pair_variance])
    return practical,rows,decomp


def scale_sensitivity(grouped,exact):
    a=grouped[('acs','boost',8,'antithetic')]; b=grouped[('acs','boost_probability',8,'antithetic')]
    k=b.case_index.unique(); a=a[a.case_index.isin(k)]
    if not np.array_equal(a.seed_hex.to_numpy(),b.seed_hex.to_numpy()): raise RuntimeError('scale comparison must preserve draws')
    assert np.array_equal(a.case_index.to_numpy(),b.case_index.to_numpy()); n=len(k)
    y=exact[(exact.dataset=='acs')&(exact.model=='boost_probability')].set_index('case_index').loc[k]
    z=exact[(exact.dataset=='acs')&(exact.model=='boost')].set_index('case_index').loc[k]
    den=np.ones((n,REPEATS),dtype=bool); c=Metric.attempts(~b.signed_correct.to_numpy(dtype=bool).reshape(n,-1),den)
    d=Metric.attempts(~a.signed_correct.to_numpy(dtype=bool).reshape(n,-1),den)
    ics=np.ones(n,dtype=bool); sd=y.exact_signed_code.to_numpy()!=z.exact_signed_code.to_numpy()
    ud=y.exact_unsigned_code.to_numpy()!=z.exact_unsigned_code.to_numpy()
    out=dict(dataset='acs',model='boost',pairs=8,method='antithetic',n_cases=n,test_scales='sigmoid_probability_minus_raw_margin')
    put(out,'oracle_signed_change',Metric(sd,ics,sd,ics)); put(out,'oracle_unsigned_change',Metric(ud,ics,ud,ics))
    put(out,'p_fail',c); put(out,'raw_fail',d); put_delta(out,'scale_fail',c,d)
    estimate_change=a.signed_code.to_numpy()!=b.signed_code.to_numpy()
    am=a.emitted.to_numpy(dtype=bool)&b.emitted.to_numpy(dtype=bool)
    put(out,'candidate_change_among_both',Metric.attempts((am&estimate_change).reshape(n,-1),am.reshape(n,-1)))
    return [out]


def cost_tables(out,dev,accuracy,attempts):
    t=load_case_glob(out,'timing_*.parquet')
    te=load_case_glob(out,'exact_timing_*.parquet'); tr=load_case_glob(out,'two_timing_*.parquet')
    # Verify actual no-cache dedicated displays and row counts against the released audit.
    fresh=t.merge(attempts[attempts.rep==DEDICATED][CELL+['case_index','signed_code','predictor_rows','emitted']],on=CELL+['case_index'],suffixes=('_direct','_audit'),validate='one_to_one')
    assert len(fresh)==len(t)
    fresh['cache_display_disagreement']=(fresh.emitted_direct!=fresh.emitted_audit)|((fresh.signed_code_direct!=fresh.signed_code_audit)&fresh.emitted_direct&fresh.emitted_audit)
    fresh['row_disagreement']=fresh.emitted_direct&fresh.emitted_audit&(fresh.predictor_rows_direct!=fresh.predictor_rows_audit)
    if fresh.row_disagreement.any(): raise RuntimeError('held-out cache accounting disagrees with actual charged rows')
    d1=fresh.groupby(CELL).cache_display_disagreement.sum().reset_index()
    def tgroup(frame,keys,metrics):
        values=[]
        for k,g in frame.groupby(keys,sort=True):
            r=dict(zip(keys,k),timing_n=len(g))
            for s in ('wall_ms','cpu_ms'):
                r[s.replace('_ms','')+'_p50_ms']=float(g[s].median()); r[s.replace('_ms','')+'_p95_ms']=float(g[s].quantile(.95))
                r[s.replace('_ms','')+'_total_ms']=float(g[s].sum())
            for s in metrics:
                z=g[s].astype(float)
                r[s+'_mean']=z.mean(); r[s+'_p50']=z.median(); r[s+'_p95']=z.quantile(.95)
            values.append(r)
        return pd.DataFrame(values)
    c=tgroup(t,CELL,['booked_masks','unique_masks','predictor_rows','reused_masks','skipped_masks','emitted']).merge(d1,on=CELL,validate='one_to_one')
    exact=tgroup(te,SCORE+['method'],['predictor_rows']); two=tgroup(tr,SCORE+['pairs'],['predictor_rows','pair_booked_masks','pair_charged_unique_masks','valid_runs','agreement_emitted'])
    chosen=[]
    for row in dev['latency_tiers']:
        for method,cap in row['selected_pairs'].items(): chosen.append(dict(dataset=row['dataset'],model=row['model'],method=method,pairs=cap,pilot_tier_ms=row['tier_ms']))
    acc=accuracy[CELL+['dedicated_fail_rate','dedicated_fail_lo','dedicated_fail_hi','decision_10']]
    tier=pd.DataFrame(chosen).merge(c,on=CELL,how='left').merge(acc,on=CELL,how='left')
    tier['observed_test_under_tier']=np.where(tier.wall_p95_ms.notna(),tier.wall_p95_ms<=tier.pilot_tier_ms,None)
    return c,exact,two,tier


def make_setup(work,dev,exact,cal):
    data={}; fits={}
    for d in ('german','acs'):
        j=read_json(work/f'{d}_data_manifest.json'); data[d]={k:v for k,v in j.items() if not k.endswith('_ids_in_order')}
        data[d].update(source_url=FILES['german.data' if d=='german' else 'csv_pca.zip'][0],source_sha256=FILES['german.data' if d=='german' else 'csv_pca.zip'][1],
                       background_n=len(j['background_ids_in_order']),background_weight=1/len(j['background_ids_in_order']),
                       background_description='fit records in the smallest BLAKE2b keyed order (see data.py); IDs regenerated locally',
                       definition='original German symbolic UCI records; positive=bad credit' if d=='german' else 'CA 2024 1-year ACSIncome housing-unit eligible households; unadjusted income >50k is positive')
        fits[d]=read_json(work/f'{d}_fits.json')
    performance=[]
    for (d,m),x in exact.groupby(SCORE):
        p=x.source_target; scores=x.foreground_score; thr=.5 if m in ('rf','boost_probability') else 0.
        performance.append(dict(dataset=d,model=m,n=len(x),positive_n=int(p.sum()),auroc=roc_auc_score(p,scores),
                                balanced_accuracy=balanced_accuracy_score(p,scores>=thr),decision_threshold=thr,
                                exact_ties=int(x.exact_rank_boundary_tie.sum()),numerical_ties=int(x.numerical_rank_boundary_tie.sum()),
                                selected_zero_cases=int((x.selected_numerical_zero_count>0).sum()),score_quantum=float(x.quantum.iloc[0]),analysis_scale=float(x.score_scale.iloc[0])))
    return dict(data=data,fits=fits,heldout_predictive_and_reference=performance,development_lock_version=dev['version'],
                calibration_version=cal['version'],cohort_independence='case/household, conditional on fixed fits/background/thresholds; no survey weighting')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--work',type=Path,default=Path('work')); p.add_argument('--pilot',type=Path,default=Path('work/pilot'))
    p.add_argument('--out',type=Path,default=Path('work/results')); args=p.parse_args()
    with threadpool_limits(limits=1): summarize(args.work,args.pilot,args.out)


def summarize(work,pilot,out):
    dev,cal=require_cal(work,pilot,out)
    full=load_case_glob(out,'attempts_*.parquet').sort_values(CELL+['case_index','rep']).reset_index(drop=True)
    exact=load_case_glob(out,'exact_*of-*.parquet')
    if exact[SCORE+['case_index']].duplicated().any(): raise RuntimeError('duplicate exact rows')
    grouped={k:g for k,g in full.groupby(CELL,sort=True)}
    expected={(d,m,p,x) for d,m in matrix() for p,x in schedules(m)}
    assert expected==set(grouped)
    obs=pd.read_parquet(out/'cases'/'calibration.parquet')
    cals={(r['dataset'],r['model'],r['pairs']):r for r in cal['rules']}
    a_out=[]; a_stats={}; ag=[]; mod=[]; pol=[]; pc=[]; curve=[]; practical=[]; bd=[]; bdcase=[]; ps=[]
    for k,g in grouped.items():
        base, metrics,on,correct,uo,ids,bo,nu=basic(g,k)
        d,m,p,method=k
        n=250 if d=='german' else (128 if m=='boost_probability' else dev['acs_test_n'])
        assert base['n_cases']==n
        cases=exact[(exact.dataset==d)&(exact.model==m)].set_index('case_index').loc[ids]
        a_out.append(base); a_stats[k]=metrics
        ag.append(repeat_agreement(base,on,correct,nu('signed_code')))
        mod+=modal_comparison(base,cases,on,correct,uo,bo,nu)
        controls=cals.get((d,m,p))
        ca=obs[(obs.dataset==d)&(obs.model==m)&(obs.pairs==p)]
        pp,cc,cur,casepol=policies(base,on,correct,uo,ids,bo,nu,controls,ca)
        pol+=pp; pc+=cc; curve+=cur; ps+=casepol
        pp,bb,bdc=practical_boundaries(base,cases,g,on,correct,bo,nu)
        practical+=pp; bd+=bb; bdcase.append(bdc)
    ec=[]
    for key,v in a_stats.items():
        d,m,p,method=key
        if method=='antithetic': continue
        r=dict(zip(CELL,key),reference='antithetic')
        put_delta(r,'failed',v['fail'],a_stats[(d,m,p,'antithetic')]['fail']); ec.append(r)
    acc=pd.DataFrame(a_out)
    c,e,t,tier=cost_tables(out,dev,acc,full)
    files={'accuracy':acc,'agreement':ag,'modal':mod,'policies':pol,'policy_contrasts':pc,'curves':curve,'costs':c,
           'exact_costs':e,'two_run_costs':t,'tier':tier,'practical':practical,'boundary':bd,'scale':scale_sensitivity(grouped,exact),
           'estimator_contrasts':ec}
    for name,x in files.items(): pd.DataFrame(x).to_csv(out/f'{name}.csv',index=False)
    pd.concat(bdcase,ignore_index=True).to_parquet(out/'cases'/'boundary_summary.parquet',index=False)
    pd.DataFrame(ps).to_parquet(out/'cases'/'policy_sufficient.parquet',index=False)
    write_json(out/'setup.json',make_setup(work,dev,exact,cal))
    write_json(out/'result_manifest.json',dict(version='heldout-v1',focal=list(FOCUS),source_test_replicates=REPEATS,
        development_lock_sha256=digest(pilot/'development_lock.json'),calibration_lock_sha256=digest(out/'calibration_lock.json'),
        attempt_rows=len(full),test_exact_rows=len(exact),matrix_cells=len(expected),analysis_sources={n:digest(Path(__file__).parent/f'{n}.py') for n in ('run','inference','summarize')},
        files={str(x.relative_to(out)):dict(bytes=x.stat().st_size,sha256=digest(x)) for x in sorted(out.rglob('*')) if x.is_file() and x.name!='result_manifest.json'}))
    print(f'Wrote {len(full)} attempts over {len(expected)} held-out conditions',flush=True)

if __name__=='__main__': main()
