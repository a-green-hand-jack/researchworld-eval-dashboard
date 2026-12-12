#!/usr/bin/env python3
"""Analyze locked trajectory clocks, paired effects, controls and attempts."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd

from intervals import basic, cp, effect_meta, paired_binary, simultaneous

STATES = ('neither','G_only','F_only','G_before_F','timely','delayed')
BASE = ('base',99,95,25,'held')
VARIANTS = (BASE, ('reverse_unseen',99,95,25,'unseen'), ('fit98',98,95,25,'held'),
            ('fit100',100,95,25,'held'), ('held90',99,90,25,'held'),('held99',99,99,25,'held'),
            ('cad50',99,95,50,'held'),('cad100',99,95,100,'held'))
FOCAL = ((64,'native'),(256,'native'),(256,'scaled'))
MAIN_METRICS = ('R_F','R_G','D','L_H','fit_attained','held_attained','delayed') + tuple('state_'+s for s in STATES)
DIAG = ('first_abs','first_rel','median_abs_1_20','median_rel_1_20')
TRACE_KEYS = ('id','study','p','block','width','policy','horizon')


def jsonread(path):
    return json.loads(path.read_text()) if path.is_file() else None


def csvsave(path, table):
    df = table if isinstance(table,pd.DataFrame) else pd.DataFrame(table)
    opts = {'method':'gzip','mtime':0} if path.suffix=='.gz' else None
    df.to_csv(path,index=False, compression=opts)


def annotate_csv(path, case):
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path,float_precision='round_trip')
    except pd.errors.EmptyDataError:
        return None
    for i,k in enumerate(TRACE_KEYS):
        df.insert(i,k,case[k])
    return df


def concatenate(a,b):
    if a is None:
        return b
    if b is None:
        return a
    return pd.concat((a,b),ignore_index=True)


def collect(cases, raw):
    records, traces, diags = [], {}, {}
    for case in cases:
        rid = case['id']
        directory = raw / rid
        complete, failure, eligibility = (jsonread(directory/f'{label}.json')
                                          for label in ('complete','failure','eligibility'))
        status = ('complete' if complete is not None else 'failure' if failure is not None
                  else 'ineligible' if eligibility is not None else 'incomplete' if directory.exists()
                  else 'missing')
        spec = jsonread(directory/'spec.json')
        records.append(dict(requested=case,spec=spec,status=status,complete=complete,
                            eligibility=eligibility,failure=failure))
        tr = annotate_csv(directory/'trace.csv',case)
        diag = annotate_csv(directory/'adaptive.csv',case)
        start = spec['start'] if spec else None
        if 'resume_from' in case:
            prev = raw/case['resume_from']
            tr = concatenate(annotate_csv(prev/'trace.csv',case),tr)
            diag = concatenate(annotate_csv(prev/'adaptive.csv',case),diag)
            if status=='complete':
                prev_spec = jsonread(prev/'spec.json')
                assert prev_spec['horizon']==start and (prev/'complete.json').exists()
        if status=='complete':
            steps = list(range(start if 'fork_from' in case else 0,
                               case['horizon']+1,case['cadence']))
            assert tr is not None and tr['step'].tolist()==steps, rid
            if 'fork_from' not in case:
                assert diag is not None and diag['step'].tolist()==list(range(1,21)),rid
        if tr is not None:
            for tag in ('fit','held','unseen'):
                tr[f'{tag}_acc'] = tr[f'{tag}_correct'] / tr[f'{tag}_n']
            traces[rid] = tr
        if diag is not None:
            diags[rid] = diag
    return records,traces,diags


def pass_mask(df, tag, threshold):
    n = df[f'{tag}_n'].to_numpy()
    c = df[f'{tag}_correct'].to_numpy()
    return (n>0) & (100*c >= threshold*n)


def first_run(mask, n=3):
    if len(mask)<n:
        return None
    matches = np.flatnonzero(np.correlate(mask.astype(np.int8),np.ones(n,dtype=np.int8),'valid')==n)
    return int(matches[0]) if len(matches) else None


def event(step, mask, prefix, streak=3):
    i = first_run(mask,streak)
    end = None if i is None else i+streak
    j = None if end is None else first_run(~mask[end:])
    return {prefix+'_onset': None if i is None else int(step[i]),
            prefix+'_left': None if i is None or i==0 else int(step[i-1]),
            prefix+'_confirm': None if i is None else int(step[end-1]),
            prefix+'_reversal_onset': None if j is None else int(step[end+j]),
            prefix+'_below_after_confirm': None if i is None else int((~mask[end:]).sum()),
            prefix+'_eval_after_confirm': None if i is None else len(mask)-end}


def state(f,g):
    if f is None:
        return 'neither' if g is None else 'G_only'
    if g is None:
        return 'F_only'
    if g < f:
        return 'G_before_F'
    return 'timely' if g-f<500 else 'delayed'


def clocks(df, variant=BASE, shuffle=False, held_streak=3):
    label, fcut, gcut, cadence, gtag = variant
    data = df.loc[df.step % cadence == 0]
    steps = data.step.to_numpy()
    assert len(steps)>=max(3,held_streak) and steps[0]==0 and steps[-1]==df.horizon.iat[0]
    cap = int(steps[-max(3,held_streak)])
    fmask = pass_mask(data,'fit',fcut)
    identifiers = {k:data[k].iat[0] for k in TRACE_KEYS}
    result = dict(identifiers,variant=label,cadence=cadence,fit_percent=fcut,held_percent=gcut,
                  held_score=gtag,cap=cap,n_evals=len(steps),
                  train_n=int(data.fit_n.iat[0]),held_n=None if shuffle else int(data[f'{gtag}_n'].iat[0]),
                  fit_final=float(data.fit_acc.iat[-1]), fit_final_loss=float(data.fit_loss.iat[-1]))
    result.update(event(steps,fmask,'fit'))
    f = result['fit_onset']
    rf = cap if f is None else min(f,cap)
    result.update(fit_attained=int(f is not None),R_F=rf)
    if shuffle:
        return result
    gmask = pass_mask(data,gtag,gcut)
    result.update(event(steps,gmask,'held',held_streak))
    g = result['held_onset']
    rg = cap if g is None else g
    st = state(f,g)
    gap = (steps>=f)&(steps<=(g if g is not None else steps[-1])) if f is not None else np.zeros(len(steps),dtype=bool)
    check_gap = int(gap.sum())
    below = int((~fmask & gap).sum()) if check_gap else None
    result.update(held_attained=int(g is not None), held_final=float(data[f'{gtag}_acc'].iat[-1]),
                  held_final_loss=float(data[f'{gtag}_loss'].iat[-1]),
                  R_G=rg,D=rg-rf,L_H=max(rg-rf,0),state=st,delayed=int(st=='delayed'),
                  fit_gap_evals=check_gap,fit_below_to_gap_end=below,
                  fit_retained_to_gap_end=None if below is None else int(below==0),
                  fit_retained_after_confirm=None if f is None else int(result['fit_below_after_confirm']==0),
                  held_retained_after_confirm=None if g is None else int(result['held_below_after_confirm']==0),
                  observed_signed_delay=None if f is None or g is None else g-f)
    for label in STATES:
        result['state_'+label] = int(st==label)
    return result


def summarize(events, cases):
    intended = Counter((x['width'],x['policy']) for x in cases)
    summary = []
    for (variant,width,policy),df in events.groupby(['variant','width','policy']):
        n = len(df)
        p,H,cap = (int(df[k].iat[0]) for k in ('p','horizon','cap'))
        base = dict(variant=variant,p=p,width=width,policy=policy,horizon=H,cap=cap,
                    n_complete=n,n_intended=intended[width,policy],fit_attained=int(df.fit_attained.sum()),
                    fit_reversed=int(df.fit_reversal_onset.notna().sum()),
                    median_final_train=float(df.fit_final.median()))
        if 'state' not in df:
            summary.append(base)
            continue
        base.update(held_attained=int(df.held_attained.sum()),median_final_held=float(df.held_final.median()),
                    held_reversed=int(df.held_reversal_onset.notna().sum()),
                    fit_at_cap=int((df.fit_onset==cap).sum()),held_at_cap=int((df.held_onset==cap).sum()))
        for st in STATES:
            selected = df.loc[df.state==st]
            k = len(selected)
            lo,hi = cp(k,n)
            summary.append(dict(base,state=st,count=k,fraction=k/n,lo=lo,hi=hi,ci='marginal_CP_95',
                                gap_fit_evaluable=int(selected.fit_retained_to_gap_end.notna().sum()),
                                fit_retained_to_gap_end=int(selected.fit_retained_to_gap_end.sum()),
                                sustained_fit_reversals_in_state=int(selected.fit_reversal_onset.notna().sum()),
                                sustained_held_reversals_in_state=int(selected.held_reversal_onset.notna().sum()),
                                fit_retained_after_confirm_n=int(selected.fit_retained_after_confirm.sum()),
                                held_retained_after_confirm_n=int(selected.held_retained_after_confirm.sum()),
                                restricted_F_mean=float(selected.R_F.mean()) if k else None,
                                restricted_G_mean=float(selected.R_G.mean()) if k else None))
    return summary


def paired_cohort(df, arms):
    groups = [df[(df.width==m)&(df.policy==pol)].set_index('block') for m,pol in arms]
    blocks = sorted(set.intersection(*(set(x.index) for x in groups)))
    return blocks,[g.loc[blocks] for g in groups]


def support_of(metric,c):
    if metric.startswith('state_') or metric in ('fit_attained','held_attained','delayed','retained_fit'):
        return (-1,1)
    if metric in ('R_F','R_G','L_H','A','J_F'):
        return (-c,c)
    if metric in ('D','A_plus_B','A_minus_B','J_D','J_F_plus_J_G'):
        return (-2*c,2*c)
    return None


def units_of(metric):
    if metric in ('fit_attained','held_attained','delayed','retained_fit') or metric.startswith('state_'):
        return 'risk_difference_fraction'
    if 'abs' in metric:
        return 'weight_RMS'
    if 'rel' in metric:
        return 'relative_to_initial_RMS'
    return 'updates'


def effects(out,cases,basecomp,blocks,variables,cap,n_intended,*,joint=False):
    keys = list(variables)
    obs = np.column_stack([np.asarray(variables[k],dtype=float) for k in keys])
    supports = [support_of(k,cap) for k in keys]
    ints = simultaneous(obs,supports) if joint and blocks else None
    for j,k in enumerate(keys):
        x = obs[:,j]
        units = units_of(k)
        r = dict(basecomp,metric=k,units=units)
        r.update(effect_meta(x,n_intended,supports[j]))
        if blocks:
            interval = (ints[j] if joint else paired_binary(x) if units=='risk_difference_fraction'
                        else basic(x,supports[j]))
            r.update(interval)
        out.append(r)
        for b,v in zip(blocks,x):
            cases.append(dict(basecomp,metric=k,units=units,block=b,effect=v))


def focal_contrasts(events,dcases,n_intended,shuffle=False):
    contrasts,case_effects,transitions,matched = [],[],[],{}
    for variant,df in events.groupby('variant'):
        blocks,(a,b,c) = paired_cohort(df,FOCAL)
        matched[variant] = blocks
        cap,H,p = (int(df[k].iat[0]) for k in ('cap','horizon','p'))
        base = dict(variant=variant,p=p,horizon=H,cap=cap)
        comparisons = dict(native_width=(a,b),scaled_width=(a,c),policy_interaction=(b,c))
        for name,(left,right) in comparisons.items():
            metrics = ('R_F','fit_attained') if shuffle else MAIN_METRICS
            diffs = {k:right[k]-left[k] for k in metrics}
            effects(contrasts,case_effects,dict(base,comparison=name),blocks,diffs,cap,n_intended)
            if not shuffle:
                combos = Counter(zip(left.state,right.state))
                transitions.extend(dict(base,comparison=name,left_state=x,right_state=y,count=combos[x,y],
                                        n=len(blocks),n_intended=n_intended) for x,y in product(STATES,STATES))
        if not shuffle:
            A,B = a.R_F-b.R_F,b.R_G-a.R_G
            JF,JG = c.R_F-b.R_F,c.R_G-b.R_G
            effects(contrasts,case_effects,dict(base,comparison='P1'),blocks,
                    dict(A_plus_B=A+B,A=A,A_minus_B=A-B),cap,n_intended,joint=True)
            effects(contrasts,case_effects,dict(base,comparison='P2'),blocks,
                    dict(J_D=JG-JF,J_F=JF,J_F_plus_J_G=JF+JG),cap,n_intended,joint=True)
        if variant=='base' and len(dcases):
            use = dcases[dcases.block.isin(blocks)]
            db,(da,dn,ds) = paired_cohort(use,FOCAL)
            assert db==blocks
            for name,(left,right) in dict(native_width=(da,dn),scaled_width=(da,ds),
                                          policy_interaction=(dn,ds)).items():
                effects(contrasts,case_effects,dict(base,comparison=name),blocks,
                        {k:right[k]-left[k] for k in DIAG},cap,n_intended)
            effects(contrasts,case_effects,dict(base,comparison='diagnostic_joint'),blocks,
                    dict(native_median_rel_1_20=dn.median_rel_1_20-da.median_rel_1_20,
                         interaction_median_rel_1_20=ds.median_rel_1_20-dn.median_rel_1_20),
                    cap,n_intended,joint=True)
    return contrasts,case_effects,transitions,matched


def manipulation(records, diags):
    cases = []
    by_arm = {}
    for rr in records:
        if rr['status']!='complete':
            continue
        s = rr['spec']
        by_arm[s['block'],s['width'],s['policy']] = s
        d = diags[s['id']]
        assert d.step.tolist()==list(range(1,21))
        a,r = d.w_adaptive_rms,d.w_adaptive_relative
        cases.append(dict({k:s[k] for k in TRACE_KEYS}, train_n=s['train_n'],
                          init_w_rms=s['init_w_rms'], scale=s['scale'],
                          first_abs=float(a.iat[0]),first_rel=float(r.iat[0]),
                          median_abs_1_20=float(a.median()),median_rel_1_20=float(r.median())))
    checked = 0
    for (block,width,policy),s in by_arm.items():
        k = (block,width,'native')
        if policy!='scaled' or k not in by_arm:
            continue
        m = by_arm[k]
        for key in ('split_seed','init_seed','perm_seed','train_ids_sha256','train_labels_sha256',
                    'init_sha256','init_logits_sha256','decay_contraction','init_w_rms'):
            assert m[key]==s[key],(block,width,key)
        n = diags[m['id']].w_adaptive_rms.iat[0]
        q = diags[s['id']].w_adaptive_rms.iat[0]
        assert np.isclose(q,n*s['scale'],rtol=1e-8,atol=0), (block,width,n,q)
        checked += 1
    return pd.DataFrame(cases),checked


def trigger_extension(events, n_intended):
    base = events[events.variant=='base']
    blocks, groups = paired_cohort(base, FOCAL)
    missing = [int(len(blocks)-df.held_attained.sum()) for df in groups]
    return dict(triggered=any(x>.25*len(blocks) for x in missing) if blocks else None,
                matched_n=len(blocks), unmatched=n_intended-len(blocks),
                focal_arms=[dict(width=w,policy=p,unobserved=m) for (w,p),m in zip(FOCAL,missing)])


def fork_summary(records,traces,raw,out):
    cases, summ, contrasts, ce = [],[],[],[]
    for r in records:
        q = r['requested']
        rid,parent,H,cad = (q[k] for k in ('id','fork_from','horizon','cadence'))
        # Confirm the exact baseline event and why the case is or isn't eligible.
        base = annotate_csv(raw/parent/'trace.csv',dict(q,id=parent,study='main'))
        row = dict({k:q[k] for k in TRACE_KEYS},parent=parent,status=r['status'])
        if not (raw/parent/'complete.json').exists():
            cases.append(dict(row,eligible=None,reason='parent_incomplete'))
            continue
        assert base.step.tolist()==list(range(0,H+1,cad))
        ts = base.step.to_numpy()
        ff,gg = event(ts,pass_mask(base,'fit',99),'fit'),event(ts,pass_mask(base,'held',95),'held')
        start = ff['fit_confirm']
        if start is None or start==H or (gg['held_confirm'] is not None and gg['held_confirm']<=start):
            reason = 'no_F' if start is None else 'no_remaining_followup' if start==H else 'G_already_confirmed'
            cases.append(dict(row,eligible=0,reason=reason,parent_fit_onset=ff['fit_onset'],
                              parent_fit_confirm=start,parent_held_onset=gg['held_onset'],
                              parent_held_confirm=gg['held_confirm']))
            assert r['status'] in ('ineligible','missing','incomplete','failure'),r
            continue
        pre = base.loc[base.step<=start]
        pending = 0
        for pass_ in pass_mask(pre,'held',95)[::-1]:
            if not pass_:
                break
            pending += 1
        assert pending in (0,1,2)
        row.update(eligible=1,reason='eligible',fork_step=start,
                   held_acc_at_fork=int(pre.held_correct.iat[-1])/int(pre.held_n.iat[-1]),
                   fit_acc_at_fork=int(pre.fit_correct.iat[-1])/int(pre.fit_n.iat[-1]),
                   held_pending_at_fork=pending,parent_fit_onset=ff['fit_onset'],
                   parent_fit_confirm=start,parent_held_onset=gg['held_onset'],
                   parent_held_confirm=gg['held_confirm'],followup=H-start,
                   followup_cap=max(0,H-start-2*cad),fresh_clock_possible=int(H-start>=3*cad))
        if r['status']=='complete':
            frozen = traces[rid]
            measures = [k for k in pre if k not in TRACE_KEYS and k!='step']
            assert frozen.step.iat[0]==start
            assert np.array_equal(pre[measures].iloc[-1].to_numpy(),frozen[measures].iloc[0].to_numpy())
            for arm, t in (('unfrozen_sibling',base),('freeze_sibling',frozen)):
                post = t.loc[t.step>start]
                assert post.step.tolist()==list(range(start+cad,H+1,cad))
                pmask = pass_mask(post,'fit',99)
                g = event(post.step.to_numpy(),pass_mask(post,'held',95),arm+'_fresh_G')
                onset = g[arm+'_fresh_G_onset']
                vals = dict(fresh_G_attained=int(onset is not None),
                            fresh_R_G=(onset-start if onset is not None else row['followup_cap'])
                            if row['fresh_clock_possible'] else None,retained_fit=int(pmask.all()),
                            evals_below_fit=int((~pmask).sum()), final_fit=int(post.fit_correct.iat[-1])/int(post.fit_n.iat[-1]),
                            final_held=int(post.held_correct.iat[-1])/int(post.held_n.iat[-1]))
                row.update(g)
                row.update({arm+'_'+k:v for k,v in vals.items()})
        cases.append(row)
    df = pd.DataFrame(cases)
    for (width,policy),d in df.groupby(['width','policy']):
        comp = d[(d.eligible==1)&(d.status=='complete')]
        n_eligible = int((d.eligible==1).sum())
        n_possible = int(d.loc[d.eligible==1,'fresh_clock_possible'].sum()) if 'fresh_clock_possible' in d else 0
        enough = comp[comp.fresh_clock_possible==1] if len(comp) else comp
        b = dict(variant='fresh_post_fork',comparison='fork_frozen_minus_unfrozen',width=width,policy=policy,
                 horizon=int(d.horizon.iat[0]),p=int(d.p.iat[0]))
        row = dict(b,n_intended=len(d),n_eligible=n_eligible,n_complete=len(comp),n_fresh_clock_possible=n_possible,
                   n_pending=int((comp.held_pending_at_fork>0).sum()) if len(comp) else 0,
                   followup_min=int(comp.followup.min()) if len(comp) else None,
                   followup_max=int(comp.followup.max()) if len(comp) else None)
        if len(comp):
            for arm in ('unfrozen_sibling','freeze_sibling'):
                for k in ('fresh_G_attained','retained_fit'):
                    row[arm+'_'+k] = int(comp[arm+'_'+k].sum())
                row[arm+'_retained_fit_without_G'] = int(((comp[arm+'_retained_fit']==1)&
                                                           (comp[arm+'_fresh_G_attained']==0)).sum())
                row[arm+'_median_final_held'] = float(comp[arm+'_final_held'].median())
            effects(contrasts,ce,b,comp.block.tolist(),
                    dict(held_attained=comp.freeze_sibling_fresh_G_attained-comp.unfrozen_sibling_fresh_G_attained,
                         retained_fit=comp.freeze_sibling_retained_fit-comp.unfrozen_sibling_retained_fit),
                    b['horizon'],n_eligible)
            if len(enough):
                effects(contrasts,ce,b,enough.block.tolist(),
                        dict(R_G=enough.freeze_sibling_fresh_R_G-enough.unfrozen_sibling_fresh_R_G),
                        b['horizon'],n_possible)
        summ.append(row)
    csvsave(out/'fork_cases.csv',df)
    csvsave(out/'fork_summary.csv',summ)
    csvsave(out/'contrasts.csv',contrasts)
    csvsave(out/'case_effects.csv',ce)


def compare_recipes(output):
    """Separate clock and occurrence comparisons on shared p=31 blocks; exploratory."""
    ans,ce = [],[]
    for recipe in ('high_decay','no_decay'):
        left_path,right_path = [output/x/'events.csv' for x in ('main',recipe)]
        if not left_path.exists() or not right_path.exists():
            continue
        a,b = (pd.read_csv(t).query("variant == 'base'") for t in (left_path,right_path))
        for m,pol in FOCAL:
            x,y = (t[(t.width==m)&(t.policy==pol)].set_index('block') for t in (a,b))
            ix = sorted(set(x.index)&set(y.index))
            if not ix:
                continue
            x,y = x.loc[ix],y.loc[ix]
            assert x.cap.tolist()==y.cap.tolist()
            effects(ans,ce,dict(comparison=recipe+'_minus_main',width=m,policy=pol,p=31,variant='base',
                                horizon=int(x.horizon.iat[0]),cap=int(x.cap.iat[0])),
                    ix,{k:y[k]-x[k] for k in MAIN_METRICS},int(x.cap.iat[0]),24)
        l,r = (pd.read_csv(output/z/'case_effects.csv').query("variant == 'base'") for z in ('main',recipe))
        for policy in ('native_width','scaled_width','policy_interaction'):
            # Difference between width contrasts (binary difference-of-differences not summarized as binary).
            for k in ('R_F','R_G','D','L_H'):
                x,y = (t[(t.comparison==policy)&(t.metric==k)].set_index('block') for t in (l,r))
                ix = sorted(set(x.index)&set(y.index))
                if not ix:
                    continue
                c = int(x.cap.iat[0]); h = int(x.horizon.iat[0])
                effects(ans,ce,dict(comparison=recipe+'_minus_main_'+policy,p=31,variant='base',horizon=h,cap=c),
                        ix,{k:y.loc[ix].effect-x.loc[ix].effect},2*c,24)
    if ans:
        csvsave(output/'recipe_contrasts.csv',ans)
        csvsave(output/'recipe_case_effects.csv',ce)


def analyze_study(name, config, raw, output, trigger_only):
    cases = jsonread(config/f'{name}.json')
    records,tr,ad = collect(cases,raw)
    counts = Counter(r['status'] for r in records)
    print(name,dict(counts),flush=True)
    rows, variants = [], VARIANTS
    if trigger_only:
        variants = (BASE,)
    if name=='shuffle':
        variants = tuple(v for v in variants if v[0] not in ('reverse_unseen','held90','held99'))
    if name!='freeze':
        for r in records:
            if r['status']=='complete':
                rows.extend(clocks(tr[r['requested']['id']],v,shuffle=name=='shuffle') for v in variants)
    events = pd.DataFrame(rows)
    n_intended = len({x['block'] for x in cases})
    trigger = trigger_extension(events,n_intended) if name in ('main','transfer') and len(events) else None
    if trigger_only:
        assert name in ('main','transfer')
        if counts['missing'] or counts['incomplete']:
            raise RuntimeError('extension trigger requires resolved original-H runs')
        print(json.dumps(trigger),flush=True)
        return
    out = output/name
    out.mkdir(parents=True,exist_ok=True)
    with (out/'runs.jsonl').open('w') as f:
        for r in records:
            f.write(json.dumps(r,allow_nan=False)+'\n')
    if len(tr):
        csvsave(out/'trace.csv.gz',pd.concat(tr.values(),ignore_index=True))
    if len(ad):
        csvsave(out/'adaptive.csv.gz',pd.concat(ad.values(),ignore_index=True))
    detail = dict(study=name,status_counts=counts,horizon=cases[0]['horizon'],variants=list(variants),
                  intended_blocks=n_intended,expected_cases=len(cases),extension_trigger=trigger,
                  design_cadence=cases[0]['cadence'],p=cases[0]['p'])
    if name=='freeze':
        fork_summary(records,tr,raw,out)
    elif len(events):
        d,checked = manipulation(records,ad)
        contrasts,ec,trans,matched = focal_contrasts(events,d,n_intended,shuffle=name=='shuffle')
        detail.update(matched_blocks=matched,validated_policy_pairs=checked)
        csvsave(out/'events.csv',events)
        csvsave(out/'states.csv',summarize(events,cases))
        csvsave(out/'contrasts.csv',contrasts)
        csvsave(out/'case_effects.csv',ec)
        if trans:
            csvsave(out/'transitions.csv',trans)
        csvsave(out/'run_diagnostics.csv',d)
    (out/'analysis.json').write_text(json.dumps(detail,indent=2,allow_nan=False)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,default=Path('configs'))
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('results'))
    p.add_argument('--studies',nargs='+',required=True)
    p.add_argument('--trigger-only',action='store_true')
    args = p.parse_args()
    for name in args.studies:
        analyze_study(name,args.config,args.raw,args.output,args.trigger_only)
    if not args.trigger_only:
        compare_recipes(args.output)


if __name__=='__main__':
    main()
