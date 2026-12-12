"""Verify every locked shard before reduction; emit authoritative, keyed audit results."""
import argparse
from collections import defaultdict
import gzip
from pathlib import Path

import numpy as np
import pandas as pd

from .metrics import (DRAWS, bounded_success, clopper, cost, fixed_roster, gap_difference, group_mean,
                      group_ratio, matrix, pair_counts, paired_diff, score_cell, trial_support)
from .pipeline import (FAMILIES, fingerprint, fit_metrics, read_json, runtime, source_inventory,
                       expect_task, verify_shard, write_json, oracle_mode)

ENDPOINTS = ('joint','signed','vector')
SOURCES = {'GC':'UCI Statlog German Credit, original german.data',
           'ACS':'2018 California ACS 1-year person PUMS, folktables ACSIncome 0.0.12',
           'PD':'OpenML 37 diabetes v1'}


def key(cell, cap=128, method='KERNEL'):
    return {'dataset':cell[0],'model':cell[1],'cap':cap,'method':method}


def practical(rate, margin=.05):
    lo,hi = rate['lo'],rate['hi']
    if lo is None or hi is None:
        return 'unresolved'
    if lo>margin:
        return 'above_positive_margin'
    if hi<-margin:
        return 'below_negative_margin'
    if lo>=-margin and hi<=margin:
        return 'inside_practical_band'
    return 'unresolved'


def one(cell,kernel,scope):
    r = kernel[kernel.repeat.eq(0)]
    n,s,u = len(r),int(r.joint.eq(1.).sum()),int(r.joint.isna().sum())
    assert n==r.case.nunique()
    ci = clopper(s,s+u,n,8)
    decision = 'sufficient' if ci['lo']>=.90 else 'insufficient' if ci['hi']<.90 else 'unresolved'
    return {**key(cell),'joint':ci,'fixed_roster':fixed_roster(s,s+u,n,8),'decision':decision,
            'pass':s,'unknown':u,'valid':int(r.valid.sum()),'known':int(r.known.sum()),'support':trial_support(r)}


def as_case_rows(cell,payload,cases,cap,method):
    return pd.DataFrame({**key(cell,cap,method),'case':cases,**payload})


def rate_panel(cell,approx,scope,cases,R):
    by_arm,blocks,rows,supports = {},[],[],{}
    for (m,q), f in approx.groupby(['method','cap'],sort=True):
        sup = trial_support(f)
        supports[m,q] = sup
        k = key(cell,int(q),m)
        mats = {e:matrix(f,'repeat',e,cases,range(R)).astype(float) for e in (*ENDPOINTS,'k1','unsigned','e05','e20')}
        vectors = {e:bounded_success(x) for e,x in mats.items()}
        by_arm[m,q] = vectors
        local = {e:group_mean(*vectors[e],scope) for e in ENDPOINTS}
        extra = {e:group_mean(*vectors[e],scope) for e in ('k1','unsigned','e05','e20')}
        # Recomputed joint threshold alternatives, not product of component pass rates.
        for tol in ('e05','e20'):
            a,b=mats['signed'],mats[tol]
            h=np.where((a==0)|(b==0),0.,a*b)
            extra[f'joint_{tol}'] = group_mean(*bounded_success(h),scope)
        not_tied = f.groupby('case').tied.first().reindex(cases).eq(False).to_numpy()
        for e in ('joint','signed'):
            arr=[v[not_tied] for v in vectors[e]]
            extra[f'{e}_known_not_tied'] = group_mean(*arr,f'{scope}-known-not-tied')
        ov=f.loc[f.valid&f.known,'overlap'].astype(float)
        extra['known_valid_mean_signed_overlap'] = float(ov.mean()) if len(ov) else None
        error = {col:({str(p):float(np.quantile(a,p)) for p in [.10,.5,.90,.95,.99,1.]}
                      if len(a:=f[col].dropna()) else None) for col in ('error','raw_error')}
        rows.append({**k,**local,'support':sup,'cost':cost(f),'sensitivity':extra,'error_quantiles':error})
        p = {f'{e}_{stat}':np.isnan(a).sum(axis=1) if stat=='unknown' else (a==1.).sum(axis=1)
             for e,a in mats.items() for stat in ('pass','unknown')}
        # Independence is at the group; attempt IDs survive in trials_scored.parquet.
        for field in ('valid','known','saturated'):
            p[field] = (matrix(f,'repeat',field,cases,range(R))==True).sum(axis=1)
        blocks.append(as_case_rows(cell,{**p,'scheduled':R,'attempted':R},cases,q,m))
    deltas=[]
    for (m,q), vec in by_arm.items():
        if m=='KERNEL':
            continue
        ref=by_arm['KERNEL',q]
        d = {e:paired_diff(vec[e],ref[e],scope) for e in ENDPOINTS}
        deltas.append({**key(cell,int(q),m),'reference':'KERNEL',**d,
                       'practical_joint':practical(d['joint']),
                       'support_method':supports[m,q],'support_kernel':supports['KERNEL',q]})
    delta = {e:paired_diff(by_arm['KERNEL',512][e],by_arm['KERNEL',64][e],scope) for e in ENDPOINTS}
    budget = {**key(cell,0),'cap_high':512,'cap_low':64,**delta,'practical_joint':practical(delta['joint']),
              'support_low':supports['KERNEL',64],'support_high':supports['KERNEL',512]}
    return rows,deltas,budget,blocks


def agreement(cell,f,scope,cases,R):
    mat=lambda field:matrix(f,'repeat',field,cases,range(R))
    d,v,s,j = mat('display'),mat('valid'),mat('signed').astype(float),mat('joint').astype(float)
    cases_df = pd.DataFrame([pair_counts(*z) for z in zip(d,v,s,j)])
    pair_counts_sum = {k:int(cases_df[k].sum()) for k in ('pair_total','pair_valid','pair_agree','pair_unknown')}
    n,a,u,w = len(cases),int(cases_df.anchor_agree.sum()),int(cases_df.anchor_unknown.sum()),int(cases_df.anchor_wrong.sum())
    cp = clopper(w,w+u,a,5)
    decision='unresolved'
    if a:
        if cp['lo']>.10:
            decision='refutes_low_risk'
        elif a>=51 and cp['hi']<=.10:
            decision='supports_low_risk'
    div=cases_df.pair_total.to_numpy()
    q=cases_df.pair_agree.to_numpy()/div
    sl=cases_df.pair_wrong.to_numpy()/div
    sh=sl+cases_df.pair_unknown.to_numpy()/div
    jl=cases_df.oriented_joint_fail.to_numpy()/(2*div)
    jh=jl+cases_df.oriented_joint_unknown.to_numpy()/(2*div)
    ret = {**key(cell),'q':group_mean(q,q,scope),'w':group_mean(sl,sh,scope),
            'w_given_q':group_ratio(sl,sh,q,scope),'joint_given_q':group_ratio(jl,jh,q,scope),
            'ungated_signed':group_mean(*bounded_success(1-s),scope),
            'ungated_joint':group_mean(*bounded_success(1-j),scope),'support':trial_support(f),
            **pair_counts_sum,'agree_groups':int((q>0).sum()),
            'anchor':{'n':n,'agree':a,'wrong':w,'unknown':u,'risk':cp,'decision':decision,
                      'low_risk_support_floor':51,'thin':a<51,'fixed_roster':fixed_roster(w,w+u,n,5,a)}}
    cases_df=cases_df.assign(**key(cell),case=cases,ungated_signed_fail=(s==0.).sum(axis=1),
                             ungated_joint_fail=(j==0.).sum(axis=1),ungated_unknown=np.isnan(j).sum(axis=1))
    return ret,cases_df


def release(cell,low,high,scope,cases):
    FIELDS=('cpu_s','wall_s','model_rows','model_calls','charged','unique','varying')
    policies={}; blocks=[]; summary={}
    for pmode,f,reps in [('gate64',low,[0,1]),('solo128',high,[0])]:
        f=f[f.repeat.isin(reps)]
        mat=lambda field: matrix(f,'repeat',field,cases,reps)
        v=mat('valid')
        if pmode=='gate64':
            d=mat('display')
            yes=(v[:,0]&v[:,1]) & (d[:,0]==d[:,1])
            withheld=np.where(~v[:,0],'first_nonreturn',np.where(~v[:,1],'second_nonreturn',
                              np.where(yes,'','display_disagrees')))
        else:
            yes=v[:,0].astype(bool)
            withheld=np.where(yes,'','nonreturn')
        j=mat('joint')[:,0].astype(float)
        passing=np.where(yes,j,0.)
        failing=np.where(yes,1.-j,0.)
        columns={k:mat(k).astype(float).sum(axis=1) for k in FIELDS}
        if pmode=='gate64':
            # Total distinct masks across two calls is not the sum of distinct masks in each.
            columns.pop('unique'); columns.pop('varying')
        c=pd.DataFrame(columns)
        b={k:bounded_success(M[:,None]) for k,M in [('coverage',yes),('passing',passing),('failing',failing)]}
        policies[pmode]=b
        summary[pmode]={k:group_mean(*v,scope) for k,v in b.items()}
        summary[pmode].update(eligible=len(cases),release=int(yes.sum()),withheld=int((~yes).sum()),
                              unknown=int(np.isnan(passing).sum()),pass_release=int((passing==1).sum()),
                              fail_release=int((failing==1).sum()),cost=cost(c),support=trial_support(f),
                              withholding_reasons={k:int((withheld==k).sum()) for k in sorted(set(withheld)-{''})})
        blocks.append(c.assign(dataset=cell[0],model=cell[1],case=cases,policy=pmode,released=yes,
                               passing=passing,failing=failing,withheld_reason=withheld))
    dg = {e:paired_diff(policies['gate64'][e],policies['solo128'][e],scope) for e in ('coverage','passing','failing')}
    return {'dataset':cell[0],'model':cell[1],**summary,'delta':dg},pd.concat(blocks,ignore_index=True)


def gap(cell,f,scope,cases,R):
    relevant=['fragile','intermediate','separated']
    strata=[]; group_fail={}
    assigned=f[f.repeat.eq(0)].set_index('case').loc[cases,'stratum']
    for s in relevant:
        subset=assigned.index[assigned.eq(s)].to_list()
        sub=f[f.case.isin(subset)]
        a=matrix(sub,'repeat','signed',subset,range(R)).astype(float)
        v=matrix(sub,'repeat','valid',subset,range(R)).astype(bool)
        if not np.isfinite(a).all():
            raise ValueError('Known radius requires known truth')
        cases_fail=1-a.mean(axis=1)
        pure=((a==0)&v).mean(axis=1)
        no_return=(~v).mean(axis=1)
        if not np.allclose(cases_fail,pure+no_return):
            raise ValueError('Signed delivery failure must partition by return status')
        group_fail[s]=cases_fail
        sc=f'{scope}-radius-{s}'
        strata.append({'stratum':s,'support':trial_support(sub),
                       'signed_failure':group_mean(cases_fail,cases_fail,sc),
                       'mismatch_per_eligible':group_mean(pure,pure,sc),
                       'valid_mismatch':group_ratio(pure,pure,v.mean(axis=1),sc),
                       'nonreturn':group_mean(no_return,no_return,sc),
                       'mismatch_count':int(((a==0)&v).sum()),'nonreturn_count':int((~v).sum())})
    diff=gap_difference(group_fail['fragile'],group_fail['separated'],scope)
    floor_met=min(len(group_fail[s]) for s in ('fragile','separated'))>=20
    decision='unresolved'
    if floor_met and not diff['degenerate'] and not diff['undefined']:
        if diff['lo']>=.10:
            decision='supports_practical_gap'
        elif diff['hi']<.10:
            decision='rules_out_practical_gap'
    violations=int((f.inside&f.mismatch.eq(True)).sum())
    if violations:
        raise RuntimeError(f'Sufficient-radius arithmetic/score violation {cell}: {violations}')
    return {**key(cell),'strata':strata,'difference':diff,'decision':decision,
            'unclassified':int(assigned.eq('unclassified').sum()),'bound_violations':violations,
            'inside_valid':int(f.inside.sum()),'stratum_floor_met':floor_met,'stratum_floor':20,
            'support':trial_support(f)}


def native_and_setup(cell,f,scores,lock,work):
    d,m=cell
    native=[]
    for method,g in f[f.cap.eq(0)].groupby('method',sort=True):
        ref=g[g.status.eq('ok')]
        delta=pd.to_numeric(g.get('reference_max_diff',pd.Series(dtype=float)),errors='coerce').dropna()
        native.append({**key(cell,0,method),'attempted':len(g),'eligible':len(g),'scheduled':len(g),'valid':len(ref),
                       'oracle':'tree' if method=='TREE_NATIVE' else oracle_mode(*cell),
                       'parity_checks':len(delta),'max_reference_difference':float(delta.max()) if len(delta) else None,
                       'reasons':{str(k):int(v) for k,v in g.loc[g.status.ne('ok'),'reason'].value_counts().items()},
                       'cost':cost(g)})
    ident=lock['identity']
    counts=ident['counts'][d]
    fit = read_json(work/'fits'/f'{d}_{m}'/'fit.json')
    oracle=next(r for r in native if r['method']=='EXACT')
    n=counts['selected_rows']['test']
    if n!=len(scores) or scores.case.nunique()!=n:
        raise ValueError('Predictive evaluation cohort mismatch')
    setup={'dataset':d,'model':m,'source':SOURCES[d],'split_rows':counts['split_rows'],
           'split_groups':counts['split_groups'],'used_rows':counts['selected_rows'],
           'p':len(counts['features']),'encoded_p':fit['n_encoded'],'background_n':len(counts['background_rows']),
           'oracle':oracle['oracle'],'oracle_known':oracle['valid'],'n':n,
           'shap_version':ident['runtime']['packages']['shap'],**fit_metrics(scores,scores.score.to_numpy())}
    return native,setup


def terminal(frame,path):
    slim = pd.DataFrame({'panel':'test_'+frame.dataset+'_'+frame.model,'case':frame.case,'method':frame.method,
                         'config':[f'Q{x:03}' if x else 'native' for x in frame.cap], 'seed':frame.rng,
                         'fingerprint':frame.fingerprint,'status':frame.status,
                         'value':[format(v,'.17g') if s=='ok' else '' for v,s in zip(frame.eff_resid,frame.status)],
                         'reason':frame.reason})
    slim.to_csv(path,index=False)


def run(work,out):
    lock=read_json(work/'lock.json')
    ident=lock['identity']
    if lock['fingerprint']!=fingerprint(ident) or ident['source']!=source_inventory() or ident['runtime']!=runtime():
        raise ValueError('Stale source, runtime, or lock')
    planned=read_json(work/'expected.json')
    reproduced=[row for task in ident['tasks'] for row in expect_task(task)]
    if planned!={'fingerprint':lock['fingerprint'],'cells':reproduced} or ident['roster_sha256']!=fingerprint(reproduced):
        raise ValueError('Reference roster mismatch')
    out.mkdir(parents=True,exist_ok=True)
    # First validate the complete shard roster and companion fingerprints before scoring/aggregation.
    expected_dirs = {f'{t["dataset"]}_{t["model"]}_{t["start"]:04}' for t in ident['tasks']}
    observed = {p.name for p in (work/'shards').iterdir() if p.is_dir()}
    if expected_dirs!=observed:
        raise ValueError(f'Shard directory roster mismatch: extra {sorted(observed-expected_dirs)}, missing {sorted(expected_dirs-observed)}')
    blocks=defaultdict(list); companions=defaultdict(list); runs=[]
    for t in ident['tasks']:
        cell=t['dataset'],t['model']
        name=f'{cell[0]}_{cell[1]}_{t["start"]:04}'
        frame,di=verify_shard(t,lock['fingerprint'],work/'shards'/name)
        blocks[cell].append(frame)
        companions[cell].extend(di['case_scores'])
        runs.append({'dataset':cell[0],'model':cell[1],'shard':name,**{k:v for k,v in di.items() if k!='case_scores'}})
    summary={k:[] for k in ('one','rates','budget_delta','agreement','release','gap','method_delta','native','setup')}
    rates,agreements,releases,scored,raw,endpoints = [],[],[],[],[],[]
    R=ident['repeat']
    for cell in FAMILIES:
        frame=pd.concat(blocks[cell],ignore_index=True).sort_values(['case','method','cap','repeat']).reset_index(drop=True)
        scores=pd.DataFrame(companions[cell]).sort_values('case').reset_index(drop=True)
        cases=scores.case.to_list()
        if set(frame.case)!=set(cases) or not frame.groupby('case').score.nunique().eq(1).all():
            raise ValueError(f'Outcome case mismatch: {cell}')
        match=scores.set_index('case').loc[frame.case,'score'].to_numpy()
        if not np.array_equal(match,frame.score.to_numpy()):
            raise ValueError(f'Score value companion mismatch: {cell}')
        s = score_cell(frame)
        k = s[s.method.eq('KERNEL')&s.cap.eq(128)]
        scope=cell[0]  # same outer group ordering & resamples for models on one dataset
        summary['one'].append(one(cell,k,scope))
        a,b,c,d=rate_panel(cell,s,scope,cases,R)
        summary['rates'].extend(a); summary['method_delta'].extend(b); summary['budget_delta'].append(c); rates.extend(d)
        a,b=native_and_setup(cell,frame,scores,lock,work)
        summary['native'].extend(a); summary['setup'].append(b)
        if cell[1]!='LR':
            a,b=agreement(cell,k,scope,cases,R); summary['agreement'].append(a); agreements.append(b)
            low=s[s.method.eq('KERNEL')&s.cap.eq(64)]
            a,b=release(cell,low,k,scope,cases); summary['release'].append(a); releases.append(b)
            summary['gap'].append(gap(cell,k,scope,cases,R))
        scored.append(s); raw.append(frame)
    frames={'trials_scored':scored,'cases_rates':rates,'cases_agreement':agreements,'cases_release':releases}
    for name,parts in frames.items():
        pd.concat(parts,ignore_index=True).assign(lock_fingerprint=lock['fingerprint']).to_parquet(out/f'{name}.parquet',index=False)
    terminal(pd.concat(raw,ignore_index=True),out/'terminal.csv')
    write_json(out/'shard_diagnostics.json',runs)
    write_json(out/'summary.json',{'fingerprint':lock['fingerprint'],'bootstrap_draws':DRAWS,**summary})
    print(f'Validated and scored {len(reproduced)} terminals; {len(ident["tasks"])} production shards: {out}',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    arg=parser.parse_args()
    run(arg.work,arg.out)


if __name__=='__main__':
    main()
