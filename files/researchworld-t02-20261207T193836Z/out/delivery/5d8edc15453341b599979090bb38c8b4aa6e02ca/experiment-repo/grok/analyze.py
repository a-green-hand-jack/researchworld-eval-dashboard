"""Derive all-assigned clocks, validation, and contrasts from committed block receipts."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from scipy.stats import beta, t

from .disposition import KIND, open_slot
from .engine import ARMS, METRICS, READOUTS, digest, first_sustained, table
from .lock import verify_source
from .worker import config_for, ids_for, read_plan, sha

DELTA = .05
TAIL = .005
MIX = np.array([.125,.25,.50,.75,.95])
WEIGHTS = np.array([.05,.10,.20,.25,.40])
PRIMARY = ('native_L','native_F','native_G','native_order','fork_G')
SECONDARY = ('middle_L','middle_F','middle_G','birth_L','birth_F','birth_G','fork_L','fork_F')


def log_wealth(x, m, sign):
    x = np.asarray(x)
    return logsumexp(np.log(WEIGHTS) + np.log1p(sign*MIX[:,None]*(x-m)/(1+sign*m)).sum(axis=1))


def e_interval(x, tail=TAIL, support=1.):
    """Registered e-mixture inversion; bound missing effects over [-support,support]."""
    x = np.asarray(x,dtype=float)/support
    assert np.all(np.isnan(x) | (np.abs(x)<=1+1e-12))
    x = np.clip(x,-1,1)
    thresh = -np.log(tail)
    endpoints = []
    for sign in (1,-1):
        # Reflect upper-bound problem about zero; always invert a lower test.
        values = np.where(np.isnan(x), -1., sign*x)
        lo, hi = -1., 1.
        for _ in range(52):
            m = (hi+lo)*.5
            if log_wealth(values,m,1) >= thresh:
                lo = m
            else:
                hi = m
        endpoints.append(lo*sign*support)
    return endpoints


def cp_upper(k, n, alpha=.05):
    if n == 0:
        return None
    return float(beta.ppf(1-alpha,k+1,n-k)) if k<n else 1.


def est(x, tail=TAIL, support=1.):
    complete = np.asarray([v for v in x if v is not None],dtype=float)
    n=len(x); k=len(complete)
    m = float(complete.mean()) if k else None
    median = float(np.median(complete)) if k else None
    sd = float(complete.std(ddof=1)) if k>1 else None
    sens = None
    if sd is not None:
        h = float(t.ppf(.975,k-1)*sd/np.sqrt(k))
        sens = [m-h,m+h]
    return dict(mean=m if k==n else None, complete_case_mean=m, complete_case_median=median,
        complete_case_sd=sd, n=n, n_known=k, e_ci=e_interval(x,tail,support), one_sided_alpha=tail,
        paired_t95_complete_case=sens, actual_gt_margin_abs=int((np.abs(complete)>DELTA+1e-12).sum()),
        abs_gt_margin_fraction_upper95=cp_upper(int((np.abs(complete)>DELTA+1e-12).sum())+n-k,n))


def gap(x, y):
    return None if x is None or y is None else x-y


def verified(checks):
    c, fs, b0 = (checks[k] for k in ('fork','first_step','B0'))
    if c is None or fs is None:
        return False
    for at in [c] + ([b0] if b0 is not None else []):
        if (at['old_state_params_maxabs'] != 0 or at['full_table_logit_maxabs'] > 1e-6 or
            at['full_table_prediction_disagreements'] != 0 or at['full_table_ce_abs'] > 1e-6 or
            at['newborn_adam_state_entries'] != 0):
            return False
    return (fs['old_grad_maxabs']==fs['old_state_params_maxabs']==0 and
            fs['old_adam_steps']==[checks['fit']+1]*3 and fs['newborn_adam_steps']==[1]*3)


def state(f,g,failed,H,reason='numerical_failure'):
    if failed and (f is None or g is None):
        return 'event_unknown_'+reason
    if f is None:
        return 'neither' if g is None else 'G_without_F'
    if g is None:
        return 'F_only'
    if g < f:
        return 'G_before_F'
    return 'delayed' if 20*(g-f)>=H else 'quick_or_tie'


def get_tape(data, arm):
    if arm not in data:
        return np.zeros(0,dtype=np.int32),np.zeros((0,3,len(METRICS)))
    return data[arm+'_updates'], data[arm]


def missing_block(d,cfg):
    # Design membership is reconstructible even in a failed production slot.
    # It supplies identified denominators, not a synthetic scored trajectory.
    _,_,_,tr,ho=table(d['block'],cfg['prime'],cfg['fraction'])
    rec=d | dict(config=cfg,checks=dict(fit=None,B0=None,fork=None,first_step=None,sham=None),
        split_sha256=digest(tr,ho),cpu_s=None,wall_s=None,peak_rss_kib=None,costs={})
    return analyze_block(rec,dict(train_ids=tr,holdout_ids=ho))


def analyze_block(rec, data):
    cfg, ck = rec['config'],rec['checks']
    H, stride = cfg['horizon'],cfg['cadence']
    sizes = [len(data['train_ids']),len(data['holdout_ids'])]
    _,_,_,tr,ho = table(rec['block'],cfg['prime'],cfg['fraction'])
    assert digest(tr,ho)==rec['split_sha256'] and np.array_equal(tr,data['train_ids']) and np.array_equal(ho,data['holdout_ids'])
    nU,nX = get_tape(data,'N')
    audit_ok = verified(ck)
    producer_failure = rec.get('disposition')==KIND
    invalid_bf = ck['fork'] is not None and not audit_ok
    row=dict(block=rec['block'],panel=rec['panel'], split_sha256=rec['split_sha256'],
             execution_disposition=KIND if producer_failure else 'committed_worker_receipt',
             producer_failure_reason=rec.get('reason'),
             BF_realized_invalid_F=None,BF_realized_invalid_G=None,BF_realized_invalid_last_scored=None,
             horizon=H,cadence=stride,prime=cfg['prime'],n_train=sizes[0],n_holdout=sizes[1],
             N_width=cfg['widths'][0], M_width=cfg['widths'][1], W_width=cfg['widths'][2],
             B0_width=cfg['widths'][2], BF_initial_width=cfg['widths'][0],
             BF_final_width=cfg['widths'][2] if ck['fork'] is not None else cfg['widths'][0],
             cpu_s=rec['cpu_s'],wall_s=rec['wall_s'],peak_rss_kib=rec['peak_rss_kib'],
             fork_attach=ck['fork'] is not None, fork_valid=audit_ok,
             B0_logit_gap=ck['B0']['full_table_logit_maxabs'] if ck['B0'] else None,
             fork_logit_gap=ck['fork']['full_table_logit_maxabs'] if ck['fork'] else None,
             first_old_grad_gap=ck['first_step']['old_grad_maxabs'] if ck['first_step'] else None,
             first_old_update_state_gap=ck['first_step']['old_state_params_maxabs'] if ck['first_step'] else None,
             sham_logit_gap=ck['sham']['max_full_logits_gap'] if ck['sham'] else None,
             sham_param_state_gap=ck['sham']['terminal_old_state_gap'] if ck['sham'] else None)
    for name in (*ARMS,'Sham'):
        if name not in cfg['arms'] and name!='Sham':
            continue
        if name=='Sham' and ck['sham'] is None:
            continue
        U,X = get_tape(data,name)
        if name in ('BF','Sham'):
            i = np.ones(nU.shape,dtype=bool) if ck['fork'] is None else nU<=ck['fit']
            U,X = np.concatenate([nU[i],U]),np.concatenate([nX[i],X])
            if name=='BF' and invalid_bf:
                row['BF_realized_invalid_last_scored']=int(U[-1]) if len(U) else None
                row['BF_realized_invalid_F']=first_sustained(U,X[:,0,0],sizes[0],99)
                row['BF_realized_invalid_G']=first_sustained(U,X[:,1,0],sizes[1],95)
                # Only the genuinely observed common prefix enters policy
                # incidence. Evidence from the invalid intervention stays raw.
                U,X=nU[i],nX[i]
        row[name+'_last_scored'] = int(U[-1]) if len(U) else None
        f=first_sustained(U,X[:,0,0],sizes[0],99)
        g=first_sustained(U,X[:,1,0],sizes[1],95)
        failed = len(U)==0 or U[-1]<H
        fcap = f if f is not None else (None if failed else H)
        gcap = g if g is not None else (None if failed else H)
        reason = 'producer_failure' if producer_failure else (
            'invalid_fork' if name=='BF' and invalid_bf else 'numerical_failure')
        row.update({name+'_F':f,name+'_G':g,name+'_Fcap':fcap,name+'_Gcap':gcap,
                    name+'_L':None if fcap is None or gcap is None else max(0,gcap-fcap)/H,
                    name+'_order':None if fcap is None or gcap is None else max(0,fcap-gcap)/H,
                    name+'_state':state(f,g,failed,H,reason),name+'_fail':failed,
                    name+'_failure_type':reason if failed else None,
                    name+'_final_train':float(X[-1,0,0]/sizes[0]) if len(X) and not failed else None,
                    name+'_final_holdout':float(X[-1,1,0]/sizes[1]) if len(X) and not failed else None})
        for threshold in (10,50,90):
            row[name+f'_G{threshold}']=first_sustained(U,X[:,1,0],sizes[1],threshold)
        costs = rec['costs'].get(name,[None,None] if producer_failure else [0.,0.]); row[name+'_wall_s'],row[name+'_cpu_s']=costs
    assert ck['fit']==row['N_F']
    if 'BF' in cfg['arms']:
        f,g,gcap = (row['N_'+k] for k in ('F','G','Gcap'))
        A = f is not None and f<H and (g is None or g>f)
        A_known = f is not None or not row['N_fail']
        if f is None:
            policy_state='unresolved_failed_prefix' if row['N_fail'] else 'no_fit_noop'
        elif f==H:
            policy_state='fit_at_cap_noop'
        else:
            policy_state='waiting_at_attach' if A else 'G_already_detected_at_attach'
        row.update(A=A, A_known=A_known, fork_policy_state=policy_state, followup=H-f if f is not None else None,
            C_plus=(H-gcap)/H if A and gcap is not None else (None if A or not A_known else 0.),
            C_minus=max(0,gcap-f-stride)/H if A and gcap is not None else (None if A or not A_known else 0.),
            V=False, V_reason='invalid_prefix' if invalid_bf else ('not_waiting' if A_known else 'unresolved_failed_prefix'),
            activation_update=None, new_old_rms_ratio=None,
            activity_new_rms=None, activity_old_rms=None, fork_n_assessed=0, fork_n_train_retained=0,
            fork_retention=None, fork_min_train=None, fork_first_train_drop=None)
        if ck['fork'] is not None and audit_ok:
            assert row['BF_F']==row['N_F']
            U,x = get_tape(data,'BF')
            keep = 100*x[:,0,0]>=99*sizes[0]
            if len(keep):
                row['fork_n_assessed']=len(keep)
                row['fork_n_train_retained']=int(keep.sum())
                row['fork_retention']=float(np.mean(keep))
                row['fork_min_train']=float(x[:,0,0].min()/sizes[0])
                row['fork_first_train_drop']=int(U[np.where(~keep)[0][0]]) if not keep.all() else None
            if A:
                point = f + ((H+20*stride-1)//(20*stride))*stride
                row['activation_update']=point
                bu,bx=get_tape(data,'BF_new'); ou,ox=get_tape(data,'BF_old')
                i=np.where(bu==point)[0]; j=np.where(ou==point)[0]
                row['V_reason']='no_activity_assessment'
                if i.size and j.size:
                    new,old=bx[i[0],2,2],ox[j[0],2,2]
                    ratio=float(new/old) if old>0 else None
                    row['new_old_rms_ratio']=ratio
                    row['activity_new_rms']=float(new)
                    row['activity_old_rms']=float(old)
                    new_grad=ck['first_step']['newborn_gradient_rms']
                    row['V']=bool(audit_ok and any(v>0 for v in new_grad.values()) and new>0 and new>=.01*old)
                    row['V_reason']='verified' if row['V'] else ('invalid_prefix' if not audit_ok else 'inactive_or_small')
        for sign in ('plus','minus'):
            c=row['C_'+sign]
            row['VC_'+sign]=c if row['V'] else 0.
        if audit_ok and row['C_plus'] is not None and row['BF_Gcap'] is not None and gcap is not None:
            d=(row['BF_Gcap']-gcap)/H
            assert -row['C_minus']-1e-12<=d<=row['C_plus']+1e-12
    return fill_effects(row,cfg)


def fill_effects(row,cfg):
    H=cfg['horizon']
    for name,arm in (('native','W'),('middle','M'),('fork','BF'),('birth','B0')):
        for k in ('L','F','G','order'):
            field=k+'cap' if k in ('F','G') else k
            d=gap(row.get(arm+'_'+field),row.get('N_'+field))
            if arm=='BF' and row.get('fork_attach') and not row.get('fork_valid'):
                d=None
            row[name+'_'+k] = (d/H if d is not None and k in ('F','G') else d)
    xs = [row[k] for k in PRIMARY[:4]]
    if all(v is not None for v in xs):
        lag, fit, gen, order=xs
        assert abs(lag-(gen-fit+order))<1e-12
        row['native_R']=lag+fit
    else:
        row['native_R']=None
    return row


def avg(xs):
    xs=[v for v in xs if v is not None]
    return float(np.mean(xs)) if xs else None


def summary(rows,cfg):
    H, stride=cfg['horizon'],cfg['cadence']
    result=dict(n_assigned=len(rows), config=cfg,
        numerical_failure_blocks=sum(any(r.get(a+'_failure_type')=='numerical_failure' for a in ARMS) for r in rows),
        irrecoverable_producer_failures=[r['block'] for r in rows if r['execution_disposition']==KIND],
        invalid_fork_blocks=[r['block'] for r in rows if r['fork_attach'] and not r['fork_valid']])
    result['effects']={k:est([r[k] for r in rows],tail=TAIL if k in PRIMARY else .025) for k in (*PRIMARY,*SECONDARY)
                        if k.replace('native','W').replace('fork','BF').replace('birth','B0').replace('middle','M').split('_')[0] in cfg['arms']}
    e=result['effects']
    if 'W' in cfg['arms']:
        (loL,hiL),(loF,hiF),(loG,hiG),(loO,hiO)=[e[k]['e_ci'] for k in PRIMARY[:4]]
        R=[max(loL+loF,loG+loO),min(hiL+hiF,hiG+hiO)]
        nr=[r['native_R'] for r in rows]
        result['native_R']=dict(mean=avg(nr) if all(v is not None for v in nr) else None,
                                e_ci=R,n=len(rows),n_known=sum(v is not None for v in nr))
        result['native_early_fit_dominance']=loL>DELTA and hiF<-DELTA and loG>-DELTA and hiG<DELTA and R[0]>-DELTA and R[1]<DELTA
    result['event_states']={a:dict(Counter(r[a+'_state'] for r in rows)) for a in cfg['arms']}
    result['score_at_horizon']={a:{s:avg([r[a+'_final_'+s] for r in rows]) for s in ('train','holdout')} for a in cfg['arms']}
    result['event_detections']={a:{ev:sum(r[a+'_'+ev] is not None for r in rows) for ev in ('F','G')} for a in cfg['arms']}
    result['paired_by_H_incidence_secondary']={
        a+'_minus_N':{name:paired_binary([gap(by_H(r,a,name),by_H(r,'N',name)) for r in rows])
            for name in ('fit','generalize','delayed')} for a in cfg['arms'] if a!='N'}
    result['parameter_counts']={a:3*cfg['prime']*cfg['widths'][w] for a,w in [('N',0),('M',1),('W',2),('B0',2)] if a in cfg['arms']}
    if 'BF' in cfg['arms']:
        result['parameter_counts']['BF']=[3*cfg['prime']*cfg['widths'][w] for w in (0,2)]
    result['delta'] = DELTA
    result['registered_primary_tail_alpha'] = TAIL
    result['clock_decisions']={k:{'meaningful_positive':q['e_ci'][0]>DELTA,
        'excludes_positive_margin':q['e_ci'][1]<DELTA,'meaningful_reverse':q['e_ci'][1]<-DELTA,
        'equivalent':q['e_ci'][0]>-DELTA and q['e_ci'][1]<DELTA} for k,q in e.items() if k in PRIMARY}
    result['mean_capped_clocks']={a:{k:avg([r[a+'_'+k] for r in rows]) for k in ('Fcap','Gcap','L','order')} for a in cfg['arms']}
    if 'BF' in cfg['arms']:
        result['opportunity']=opportunity(rows,H)
    result['cost']={}
    for k in ('cpu_s','wall_s','peak_rss_kib',*[a+'_cpu_s' for a in cfg['arms']]):
        xs=[r[k] for r in rows if r[k] is not None]
        result['cost'][k]=dict(sum=sum(xs) if xs else None,median=float(np.median(xs)) if xs else None,
            max=max(xs) if xs else None,n_measured=len(xs))
    return result


def paired_binary(differences):
    assert set(differences).issubset({-1,0,1,None})
    counts=Counter(differences)
    return est(differences,tail=.025) | dict(arm_only=counts[1],N_only=counts[-1],
        concordant=counts[0],unknown=counts[None])


def by_H(row,arm,kind):
    if arm=='BF' and row.get('fork_attach') and not row.get('fork_valid'):
        f,g=row.get('N_F'),row.get('N_G')
        prefix_g=f is not None and g is not None and g<=f
        if kind=='fit':
            return 1 if f is not None else None
        if kind=='generalize':
            return 1 if prefix_g else None
        return 0 if prefix_g else None  # G≤F can never be delayed
    if kind=='delayed':
        s=row[arm+'_state']
        return None if s.startswith('event_unknown_') else int(s=='delayed')
    clock='F' if kind=='fit' else 'G'
    if row[arm+'_'+clock] is not None:
        return 1
    return None if row[arm+'_fail'] else 0


def opportunity(rows,H):
    result={
        'policy_states':dict(Counter(r['fork_policy_state'] for r in rows)),
        'n_opportunity':sum(r['A'] for r in rows), 'n_undefined_prefix_opportunity':sum(not r['A_known'] for r in rows),
        'n_verified_active':sum(r['V'] for r in rows),
        'n_waiting_with_Hquarter_followup':sum(r['A'] and r['followup']>=H/4 for r in rows),
        'n_N_fit_by_half':sum(r['N_F'] is not None and r['N_F']<=H/2 for r in rows),
        'n_N_fit_then_G_delayed':sum(r['N_state']=='delayed' for r in rows),
        'n_fork_attached':sum(r['fork_attach'] for r in rows),
        'n_invalid_attached':sum(r['fork_attach'] and not r['fork_valid'] for r in rows),
        'V_dispositions':dict(Counter(r['V_reason'] for r in rows)),
        'mean_fork_fit_retention_assessed':avg([r['fork_retention'] for r in rows])}
    for sign in ('plus','minus'):
        c, vc='C_'+sign,'VC_'+sign
        result['mean_'+c]=avg([r[c] for r in rows])
        result['mean_'+vc+'_lower_missing_as_zero']=sum(r[vc] or 0 for r in rows)/len(rows)
        result['V_by_'+c+'_positive']=dict(Counter(f'V={int(r["V"])}:headroom={"unknown" if r[c] is None else int(r[c]>0)}' for r in rows))
        result['directional_gate_'+sign]=(result['n_opportunity']/len(rows)>=.5 and
            result['mean_'+vc+'_lower_missing_as_zero']>=.1 and result['n_invalid_attached']==0)
    return result


def contrasts_between_panel(rows1,rows2):
    # Nested coverage: same block ID, same prime, matched draws. Different proper complements.
    i={r['block']:r for r in rows1}; j={r['block']:r for r in rows2}
    common=sorted(set(i)&set(j))
    assert common and all((i[k]['prime'],i[k]['horizon'])==(j[k]['prime'],j[k]['horizon']) for k in common)
    retained={key:{q:est([d[k][q] for k in common],tail=.025) for q in PRIMARY}
              for key,d in [('primary_common',i),('higher_common',j)]}
    return dict(block_ids=common, **retained, differences={q:est([gap(j[k][q],i[k][q]) for k in common],tail=.025,support=2.)
                                                        for q in PRIMARY})


def load_panel(plan_path, plan, panel, raw_root, complete=True):
    cfg=config_for(plan,panel)
    processed=[]
    missing=[]
    for block in ids_for(plan,panel):
        resolved=open_slot(raw_root/panel/str(block),plan_path,plan,panel,block)
        if resolved is None:
            missing.append(block)
            continue
        rec,raw,_=resolved
        if raw is None:
            row=missing_block(rec,cfg)
        else:
            with np.load(raw,allow_pickle=False) as data:
                row=analyze_block(rec,data)
        processed.append((row,rec,raw))
    if missing and complete:
        raise ValueError(f'{panel}: missing planned block receipts {missing}')
    return processed, missing


def _writer(stream, rows):
    if not rows:
        return
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)


def write_trajectories(processed,path):
    fields=['panel','block','arm','update','scope','denominator',*METRICS]
    with gzip.open(path,'wt',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(fields)
        for row,rec,raw in processed:
            if raw is None:
                continue
            with np.load(raw,allow_pickle=False) as data:
                for arm in READOUTS:
                    if arm.startswith('BF') and row['fork_attach'] and not row['fork_valid']:
                        continue
                    for u,metrics in zip(*get_tape(data,arm),strict=True):
                        for s,k,n in zip(('train','holdout','all'),metrics,
                            (row['n_train'],row['n_holdout'],row['prime']**2),strict=True):
                            w.writerow([row['panel'],row['block'],arm,u,s,n,*k])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',required=True,type=Path)
    parser.add_argument('--raw',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--panels',nargs='+')
    parser.add_argument('--coverage-pair',nargs=2,metavar=('PRIMARY','COVERAGE'))
    parser.add_argument('--extra-coverage-pair',action='append',nargs=2,metavar=('PRIMARY','SCOPE'),default=[])
    parser.add_argument('--allow-partial-development',action='store_true')
    parser.add_argument('--trajectories',action='store_true')
    args=parser.parse_args()
    p=read_plan(args.plan)
    if args.allow_partial_development and p['phase']!='development':
        parser.error('partial reports are allowed only for development')
    args.out.mkdir(parents=True,exist_ok=True)
    s=dict(phase=p['phase'],plan_sha256=sha(args.plan),panels={})
    amendment=verify_source(args.plan,p)
    if amendment:
        s['analysis_amendment_sha256']=amendment
    rows_by_panel={}
    for panel in (args.panels or p['panels']):
        results,missing=load_panel(args.plan,p,panel,args.raw,not args.allow_partial_development)
        if not results:
            continue
        rows=[x[0] for x in results]
        rows_by_panel[panel]=rows
        summary1=summary(rows,config_for(p,panel))
        summary1.update(missing_block_ids=missing,n_assigned=len(ids_for(p,panel)),n_analyzed=len(rows),
            training_revisions=sorted({x[1]['source_sha256'] for x in results if x[2] is not None}))
        s['panels'][panel]=summary1
        with (args.out/(panel+'_blocks.csv')).open('w',newline='') as fp:
            _writer(fp,rows)
        if args.trajectories:
            write_trajectories(results,args.out/(panel+'_trajectories.csv.gz'))
    if args.coverage_pair:
        c=contrasts_between_panel(*(rows_by_panel[k] for k in args.coverage_pair))
        s['coverage_minus_primary']=c.pop('differences')
        s['coverage_common_support']=c | {'panel_keys':list(args.coverage_pair)}
    if args.extra_coverage_pair:
        s['extra_coverage_comparisons']={b+'-minus-'+a:contrasts_between_panel(rows_by_panel[a],rows_by_panel[b])
                                        | {'panel_keys':[a,b]} for a,b in args.extra_coverage_pair}
    (args.out/'summary.json').write_text(json.dumps(s,allow_nan=False,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main()
