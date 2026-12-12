#!/usr/bin/env python3
"""Rebuild checkpoint, case, and paired contrast tables from saved run measurements."""
import argparse
import csv
from collections import Counter, defaultdict
from contextlib import contextmanager
import gzip
import io
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import beta

from train import BRANCHES, STRATA, PROBE_STEPS, atomic_json, load_json

BANKS = ('core', 'extra')
TENSORS = ('features', 'head')
BASE = (95, 3)
SENS = ((90, 3), (99, 3), (95, 1), (95, 5))
CATEGORIES = ('no_fit', 'held_only', 'fit_only', 'held_first', 'both_prompt', 'both_delayed')


@contextmanager
def out_csv(path, cols):
    """Write deterministic compressed CSV when extension is .gz."""
    if path.suffix == '.gz':
        with path.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as zipf, \
                io.TextIOWrapper(zipf, encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            yield writer
    else:
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            yield writer


def passed(correct, n, threshold):
    return (n > 0) & (correct*100 >= threshold*n)


def first(steps, hit, persistence):
    if len(hit) >= persistence:
        starts = np.flatnonzero(np.logical_and.reduce(np.lib.stride_tricks.sliding_window_view(hit,persistence), axis=1))
        if len(starts):
            i = starts[0]
            return int(steps[i]), bool(np.any(~hit[i+persistence:]))
    return None, False


def clocks(t, hit_fit, hit_hold, k, h, delay):
    fit, lost_fit = first(t,hit_fit,k)
    hold, lost_hold = first(t,hit_hold,k)
    if fit is None:
        category = 'held_only' if hold is not None else 'no_fit'
    elif hold is None:
        category = 'fit_only'
    elif hold < fit:
        category = 'held_first'
    else:
        category = 'both_delayed' if hold-fit >= delay else 'both_prompt'
    f, g = h if fit is None else fit, h if hold is None else hold
    return dict(fit_cross=fit, held_cross=hold, fit_time=f, held_time=g,
                restricted_gap=max(g-f,0), category=category, lost_fit=lost_fit, lost_held=lost_hold,
                occupancy_num=int(np.count_nonzero((t>0)&hit_fit&~hit_hold)), occupancy_n=int(np.count_nonzero(t>0)))


def family_ci(m, resamples, seed):
    """Paired blocks, centered bootstrap max standardized deviation simultaneous interval."""
    m = np.asarray(m, dtype=float)
    if len(m)<2:
        return np.full(m.shape[1], np.nan), np.full(m.shape[1], np.nan), np.full(m.shape[1], np.nan)
    rng = np.random.Generator(np.random.PCG64(seed))
    ix = rng.integers(0,len(m), size=(resamples,len(m)))
    mean = m.mean(0)
    se = m.std(0, ddof=1)/np.sqrt(len(m))
    # In degenerate columns report the sample value, not evidence for population equality.
    deviations = (m[ix].mean(1)-mean)/np.where(se>0,se,1.)
    q = np.quantile(np.max(np.abs(deviations),axis=1),.95,method='higher')
    return mean-q*se,mean+q*se,se


def validity(v):
    return None if not math.isfinite(v) else float(v)


def acc(c,n):
    return c/n if n and c>=0 else None


def key(x):
    return x['regime'], x['arm'], x['block']


def checkpoints(run, meta):
    n = run['n']
    for i,t in enumerate(run['step']):
        row = dict(meta,step=int(t))
        for b,branch in enumerate(BRANCHES):
            for s,stratum in enumerate(STRATA):
                row[f'{branch}_{stratum}_correct'] = int(run['correct'][i,b,s])
                row[f'{branch}_{stratum}_loss_sum'] = validity(run['loss_sum'][i,b,s])
        for b,bank in enumerate(BANKS):
            for s,stratum in enumerate(STRATA):
                row[f'{bank}_probe_{stratum}_correct'] = int(run['probe_correct'][i,b,s])
            for j,m in enumerate(TENSORS):
                for field in ('grad_norm','prev_update_norm','parameter_norm'):
                    row[f'{bank}_{m}_{field}'] = validity(run[field][i,b,j])
            for j,m in enumerate(('total','aligned')):
                row[f'{bank}_interaction_{m}'] = validity(run['structure_energy'][i,b,j])
        row['train_residual_sq_sum'] = validity(run['train_residual_sq_sum'][i])
        for s,stratum in enumerate(STRATA):
            row['n_'+stratum] = int(n[s])
        yield row


def source_cases(root, plan):
    for raw in plan['regimes']:
        spec = {**plan['defaults'], **raw}
        for block in spec['blocks']:
            for a in spec['arms']:
                folder = root / f"{spec['regime']}__{a['id']}__{block:06d}"
                stat = folder/'status.json'
                s = load_json(stat) if stat.exists() else None
                meta = dict(regime=spec['regime'],arm=a['id'],block=block,p=spec['p'],pct=spec['pct'])
                if s:
                    assert s['config']['spec'] == {k:v for k,v in spec.items() if k not in ('blocks','arms')}
                    assert s['config']['arm']==a and s['config']['block']==block
                tr = folder/'trace.npz'
                run = None
                if s and tr.exists():
                    with np.load(tr,allow_pickle=False) as f:
                        run = dict(f)
                    assert run['step'][0]==0 and run['step'][-1]==s['last_checkpoint']
                    assert np.all(np.diff(run['step'])==spec['cadence']) and np.all(run['n']==s['n'])
                    assert not np.any(run['correct']>run['n'])
                    assert np.all(run['correct'][:,0,1]==run['correct'][:,0,2]+run['correct'][:,0,3])
                yield meta,s,run,spec


def summarize_case(meta,s,run,h,threshold,k,delay):
    status = 'missing' if s is None else s['status']
    error = None if s is None else s['error']
    good = run is not None and run['step'][-1]>=h
    # A failure after H still leaves the documented prefix complete at H.
    if good:
        status, error = 'complete', None
    elif status=='complete':
        status = 'short'
    row = dict(meta,horizon=h,threshold_pct=threshold,persistence=k,status=status,error=error,
               last_checkpoint=None if s is None else s['last_checkpoint'],
               total_run_seconds=None if s is None else s['seconds'],
               params_total=None if s is None else s['params_total'],
               params_trainable=None if s is None else s['params_trainable'])
    row.update({c:None for c in ('fit_cross','held_cross','fit_time','held_time','restricted_gap','category',
                               'lost_fit','lost_held','occupancy_num','occupancy_n')})
    for stratum in STRATA:
        for n in ('n','end_correct','end_loss_sum'):
            row[f'{n}_{stratum}'] = None
    if good:
        keep = run['step']<=h
        t = run['step'][keep]
        c = run['correct'][keep,0]
        ns = run['n']
        row.update(clocks(t,passed(c[:,0],ns[0],threshold),passed(c[:,1],ns[1],threshold),k,h,delay))
        for j,stratum in enumerate(STRATA):
            row[f'n_{stratum}'] = int(ns[j])
            row[f'end_correct_{stratum}'] = int(c[-1,j])
            row[f'end_loss_sum_{stratum}'] = float(run['loss_sum'][keep,0,j][-1])
    return row


def triggers(cases, plan):
    selection = {(c['regime'],c['arm'],c['block']):c for c in cases}
    hits = []
    for regime in plan['regimes']:
        for comp in regime.get('extend_if_both_censored', []):
            left,right = comp
            blocks = regime['blocks']
            rows = [[selection[regime['regime'],a,b] for b in blocks] for a in (left,right)]
            for clock in ('fit_cross','held_cross'):
                cens = tuple(sum(x['status']=='complete' and x[clock] is None for x in side) for side in rows)
                if all(n>=len(blocks)*.5 for n in cens):
                    hits.append(dict(regime=regime['regime'],contrast=comp,clock=clock,censored=cens,n=len(blocks)))
    return hits


def exact_binomial(count, n, coverage):
    tail = (1-coverage)/2
    return (float(beta.ppf(tail,count,n-count+1)) if count else 0.,
            float(beta.ppf(1-tail,count+1,n-count)) if count!=n else 1.)


def group_rows(cases):
    groups = defaultdict(list)
    for row in cases:
        groups[tuple(row[k] for k in ('regime','arm','p','pct','horizon','threshold_pct','persistence'))].append(row)
    for (regime,arm,p,pct,h,th,k), group in groups.items():
        rows = [x for x in group if x['status']=='complete']
        cats = Counter(r['category'] for r in rows)
        status = Counter(r['status'] for r in group)
        ag = dict(regime=regime,arm=arm,p=p,pct=pct,horizon=h,threshold_pct=th,persistence=k,
                  planned=len(group), **{v:status[v] for v in ('complete','failed','short','missing')},
                  **{v:cats[v] for v in CATEGORIES}, fit_censored=sum(r['fit_cross'] is None for r in rows),
                  held_censored=sum(r['held_cross'] is None for r in rows), lost_fit=sum(r['lost_fit'] for r in rows),
                  lost_held=sum(r['lost_held'] for r in rows))
        for event,count in (('fit',len(rows)-ag['fit_censored']),('held',len(rows)-ag['held_censored']),
                            ('delayed',cats['both_delayed'])):
            ag[event+'_rate'] = count/len(rows) if rows else None
            ag[event+'_rate_lo'],ag[event+'_rate_hi'] = exact_binomial(count,len(rows),.95) if rows else (None,None)
        for field in ('fit_time','held_time','restricted_gap','occupancy_num','total_run_seconds'):
            ag['mean_'+field] = np.mean([r[field] for r in rows]) if rows else None
        for s in STRATA:
            ag[f'mean_end_accuracy_{s}'] = mean_clean([acc(r['end_correct_'+s],r['n_'+s]) for r in rows])
            ag[f'mean_end_loss_{s}'] = mean_clean([r['end_loss_sum_'+s]/r['n_'+s] if r['n_'+s] else None for r in rows])
        yield ag


def mean_clean(a):
    x = [v for v in a if v is not None]
    return float(np.mean(x)) if x else None


def pair_clocks(rows_left,rows_right,blocks):
    rows = []
    for b in blocks:
        lo,hi = rows_left.get(b),rows_right.get(b)
        if lo is None or hi is None or lo['status']!='complete' or hi['status']!='complete':
            continue
        f = lo['fit_time']-hi['fit_time']
        h = lo['held_time']-hi['held_time']
        rows.append((b,(f,h,f-h,lo['restricted_gap']-hi['restricted_gap']),lo,hi))
    return rows


def compare(cases, plan):
    lookup = defaultdict(dict)
    for x in cases:
        lookup[x['regime'],x['arm'],x['horizon'],x['threshold_pct'],x['persistence']][x['block']] = x
    fits, pairs = [], []
    for j,contrast in enumerate(plan.get('contrasts',[])):
        r = contrast['regime']
        right_r = contrast.get('right_regime',r)
        left, right = contrast['left'], contrast['right']
        blocks = contrast.get('blocks',next(s['blocks'] for s in plan['regimes'] if s['regime']==r))
        horizons = sorted({h for rr, aa, h, _, _ in lookup if rr==right_r and aa==right})
        for h in horizons:
            for threshold,k in (BASE,*SENS):
                pairs0 = pair_clocks(lookup[r,left,h,threshold,k],lookup[right_r,right,h,threshold,k],blocks)
                info = dict(contrast=contrast['id'],regime=r,left=left,right_regime=right_r,right=right,
                            horizon=h,threshold_pct=threshold,persistence=k,n_planned=len(blocks))
                for b,v,lo,hi in pairs0:
                    pairs.append(dict(info,block=b,A_fit=v[0],A_held=v[1],D=v[2],gap_low_minus_high=v[3],
                                      left_fit_censored=lo['fit_cross'] is None,right_fit_censored=hi['fit_cross'] is None,
                                      left_held_censored=lo['held_cross'] is None,right_held_censored=hi['held_cross'] is None))
                m = np.array([v for _,v,_,_ in pairs0],dtype=float).reshape(-1,4)
                qlo,qhi,se = family_ci(m[:,:3],plan['bootstrap_n'],plan['bootstrap_seed']+j)
                if contrast.get('decision')=='lever':
                    qlo,qhi,se = tuple(np.r_[x[0],np.nan,np.nan] for x in family_ci(m[:,0:1],plan['bootstrap_n'],plan['bootstrap_seed']+j))
                vals = m.mean(0) if len(m) else [np.nan]*4
                summary = dict(info,n_paired=len(m),A_fit=validity(vals[0]),A_held=validity(vals[1]),D=validity(vals[2]),
                               gap_low_minus_high=validity(vals[3]),family=contrast['id'],
                               left_fit_censored=sum(lo['fit_cross'] is None for _,_,lo,_ in pairs0),
                               right_fit_censored=sum(hi['fit_cross'] is None for _,_,_,hi in pairs0),
                               left_held_censored=sum(lo['held_cross'] is None for _,_,lo,_ in pairs0),
                               right_held_censored=sum(hi['held_cross'] is None for _,_,_,hi in pairs0))
                fits.append((summary,m,pairs0,contrast,(qlo,qhi,se)))
    # The predeclared main family protects all six jointly reported ordinary/hybrid contrast coordinates.
    def fkey(s):
        return (s['horizon'],s['threshold_pct'],s['persistence'])
    main = {fkey(s) for s,_,_,c,_ in fits if c.get('decision')=='primary'}
    for group in main:
        primary_idx = [i for i,(s,m,p,c,ci) in enumerate(fits) if c.get('decision')=='primary' and fkey(s)==group]
        block_lists = [tuple(b for b,*_ in fits[i][2]) for i in primary_idx]
        if len(primary_idx)!=2 or any(b!=block_lists[0] for b in block_lists):
            continue  # If missing cells break common pairing, retain per-contrast inference, not a joint decision.
        full = np.column_stack([fits[i][1][:,:3] for i in primary_idx])
        joint = family_ci(full,plan['bootstrap_n'],plan['bootstrap_seed'])
        for j,i in enumerate(primary_idx):
            s,m,p,c,_ = fits[i]
            s['family'] = 'primary_six'
            fits[i] = s,m,p,c,tuple(x[j*3:(j+1)*3] for x in joint)
    incidence = []
    for s,m,p,c,ci in fits:
        for event,metric in (('fit','fit_cross'),('held','held_cross'),('delayed','category')):
            binary = ((lambda row: row[metric]=='both_delayed') if event=='delayed' else
                      (lambda row: row[metric] is not None))
            positive = sum(binary(hi) and not binary(lo) for _,_,lo,hi in p)
            negative = sum(binary(lo) and not binary(hi) for _,_,lo,hi in p)
            common = sum(binary(lo) and binary(hi) for _,_,lo,hi in p)
            n = len(p)
            if n:
                lower_pos,upper_pos = exact_binomial(positive,n,.975)
                lower_neg,upper_neg = exact_binomial(negative,n,.975)
                low,high = lower_pos-upper_neg,upper_pos-lower_neg
            else:
                low,high = None,None
            either = common+positive+negative
            upper_any = (float(beta.ppf(.95,either+1,n-either)) if either < n else 1.) if n else None
            mean_bound = s['horizon']*upper_any if n and either==0 and event in ('fit','held') else None
            incidence.append(dict(**{k:s[k] for k in ('contrast','regime','left','right_regime','right','horizon',
                                                     'threshold_pct','persistence','n_planned','n_paired')},
                                  event=event,right_only=positive,left_only=negative,both=common,
                                  neither=n-either,rate_right_minus_left=(positive-negative)/n if n else None,
                                  lo95=low,hi95=high,rate_either_upper95=upper_any,
                                  absence_mean_abs_clock_bound95=mean_bound))
        lo,hi,se = ci
        for j,v in enumerate(('A_fit','A_held','D')):
            s[v+'_lo'] = validity(lo[j])
            s[v+'_hi'] = validity(hi[j])
            s[v+'_se'] = validity(se[j])
        s['verdict'] = 'descriptive'
        if c.get('decision')=='primary':
            if len(m)!=s['n_planned'] or s['family']!='primary_six':
                s['verdict'] = 'incomplete'
            else:
                idx = [0,2]
                margins = [plan['delta_fit'],plan['delta_separation']]
                if np.all(lo[idx]>margins):
                    s['verdict'] = 'supports_restricted_signature'
                elif np.any(hi[idx]<margins):
                    s['verdict'] = 'challenges_meaningful_restricted_signature'
                else:
                    s['verdict'] = 'inconclusive'
        elif c.get('decision')=='lever':
            frac = (len(m)-s['right_fit_censored'])/len(m) if len(m) else np.nan
            s['verdict'] = ('incomplete' if len(m)!=s['n_planned'] else
                            ('validated' if lo[0]>plan['delta_fit'] and frac>=.75 else 'not_validated'))
        else:
            pass
    return [s for s,*_ in fits],pairs,incidence


def hybrid_interaction(cases,plan):
    """Post-lock clean hybrid 2×2 interaction on the primary blocks and endpoint only."""
    arms=('freeze32','freeze512','adapt32','adapt512')
    primary=next((s for s in plan['regimes'] if s['regime']=='primary'),None)
    if primary is None or not set(arms).issubset({a['id'] for a in primary['arms']}):
        return [],[]
    h=plan['defaults']['horizon']
    lookup={(r['arm'],r['block']):r for r in cases if r['regime']=='primary' and r['arm'] in arms and
            r['horizon']==h and (r['threshold_pct'],r['persistence'])==BASE}
    meta=dict(regime='primary',p=primary.get('p',plan['defaults']['p']),pct=primary.get('pct',plan['defaults']['pct']),
              core_width=64,extra_low=32,extra_high=512,horizon=h,threshold_pct=BASE[0],persistence=BASE[1])
    rows=[]
    for block in primary['blocks']:
        if not all((arm,block) in lookup and lookup[arm,block]['status']=='complete' for arm in arms):
            continue
        row=dict(meta,block=block)
        for clock in ('fit','held'):
            obs=[lookup[a,block][clock+'_cross'] for a in arms]
            times=[lookup[a,block][clock+'_time'] for a in arms]
            for a,time,o in zip(arms,times,obs):
                row[a+'_'+clock+'_time']=time
                row[a+'_'+clock+'_observed']=o is not None
            frozen=times[0]-times[1]
            adaptive=times[2]-times[3]
            row['frozen_'+clock+'_advance']=frozen
            row['adaptive_'+clock+'_advance']=adaptive
            row['interaction_'+clock]=adaptive-frozen
        rows.append(row)
    metrics=('fit','held')
    m=np.asarray([[r['interaction_'+k] for k in metrics] for r in rows],float).reshape(-1,2)
    lo,hi,_=family_ci(m,plan['bootstrap_n'],plan['bootstrap_seed']+800)
    summary=[]
    for j,k in enumerate(metrics):
        result=dict(meta,clock=k,n_planned=len(primary['blocks']),n_complete=len(rows),
                    frozen_width_advance=mean_clean([r['frozen_'+k+'_advance'] for r in rows]),
                    adaptive_width_advance=mean_clean([r['adaptive_'+k+'_advance'] for r in rows]),
                    adaptive_minus_frozen=mean_clean([r['interaction_'+k] for r in rows]),
                    simultaneous_lo=validity(lo[j]),simultaneous_hi=validity(hi[j]))
        for a in arms:
            result[a+'_observed']=sum(r[a+'_'+k+'_observed'] for r in rows)
        result['all_four_observed']=sum(all(r[a+'_'+k+'_observed'] for a in arms) for r in rows)
        summary.append(result)
    return summary,rows


def scope_changes(pairs, plan):
    """Common-horizon effect modification; independently resample paired blocks by regime."""
    fields = ('A_fit','A_held','D')
    h = plan['defaults']['horizon']
    by = defaultdict(list)
    for r in pairs:
        if (r['threshold_pct'],r['persistence'])==BASE and r['horizon']==h:
            by[r['contrast']].append([r[k] for k in fields])
    for j,(ref,scope) in enumerate((('P1_ordinary','prime31_ordinary'),('P1_ordinary','density60_ordinary'),
                                    ('P2_frozen','prime31_frozen'),('P2_frozen','density60_frozen'))):
        a,b = np.asarray(by[ref]),np.asarray(by[scope])
        if len(a)<2 or len(b)<2:
            continue
        rng=np.random.Generator(np.random.PCG64(plan['bootstrap_seed']+400+j))
        gen = lambda m: m[rng.integers(0,len(m),(plan['bootstrap_n'],len(m)))].mean(1)
        observed=b.mean(0)-a.mean(0)
        draws=gen(b)-gen(a)
        se=np.sqrt(a.var(0,ddof=1)/len(a)+b.var(0,ddof=1)/len(b))
        deviations=(draws-observed)/np.where(se>0,se,1.)
        crit=np.quantile(np.abs(deviations).max(1),.95,method='higher')
        for k,m in enumerate(fields):
            yield dict(main=ref,scope=scope,horizon=h,metric=m,n_main_paired=len(a),n_scope_paired=len(b),
                       scope_minus_main=observed[k],lo=observed[k]-crit*se[k],hi=observed[k]+crit*se[k])


def matched_modifiers(pairs,plan):
    """Within-block difference in the width advance under gain/decay vs baseline."""
    fields = ('A_fit','A_held','D')
    by = defaultdict(dict)
    for r in pairs:
        if (r['threshold_pct'],r['persistence'])==BASE:
            by[r['contrast'],r['horizon']][r['block']]=r
    rows, out = [], []
    for modifier, h in sorted(by):
        if modifier not in ('gain_ordinary','nodecay_ordinary'):
            continue
        std = by.get(('P1_ordinary',h),{})
        mod = by[modifier,h]
        hashes = sorted(set(std) & set(mod))
        if not hashes:
            continue
        m = np.array([[mod[b][v]-std[b][v] for v in fields] for b in hashes])
        lo,hi,_ = family_ci(m,plan['bootstrap_n'],plan['bootstrap_seed']+100+h+int(modifier=='gain_ordinary'))
        for b,vec in zip(hashes,m):
            rows.append(dict(modifier=modifier,horizon=h,block=b,**dict(zip(fields,vec))))
        for j,v in enumerate(fields):
            out.append(dict(modifier=modifier,horizon=h,metric=v,n_paired=len(m),
                            modifier_minus_baseline=float(m[:,j].mean()),
                            lo=validity(lo[j]),hi=validity(hi[j]),
                            matched_baseline_mean=float(np.mean([std[b][v] for b in hashes])),
                            modifier_mean=float(np.mean([mod[b][v] for b in hashes]))))
    return out,rows


def diagnostics(traces, plan):
    """Matched, descriptive windows: per-run means followed by pairing (hybrid width, clean labels)."""
    feats = ('objective','residual','core_feature_gradient','core_feature_update',
             'core_head_gradient','core_head_update','full_held','core_held','probe_held',
             'structure_fraction','probe_minus_full','core_minus_full',
             'extra_held','extra_probe_held','extra_structure_fraction')
    nums = []
    for meta,s,r,_ in traces:
        if r is None or not len(r['step']):
            continue
        n = r['n']
        for t in (0,100,250,500,1000,2000,4000,6000,8000,12000,24000):
            q = np.flatnonzero(r['step']==t)
            if len(q)!=1:
                continue
            i = q[0]
            full = acc(r['correct'][i,0,1],n[1])
            core = acc(r['correct'][i,1,1],n[1])
            pro = acc(r['probe_correct'][i,0,1],n[1])
            en,al = r['structure_energy'][i,0]
            een,eal = r['structure_energy'][i,1]
            nums.append(dict(meta,step=t,**dict(zip(feats,(
                r['loss_sum'][i,0,0]/n[0],np.sqrt(r['train_residual_sq_sum'][i]/n[0]),
                validity(r['grad_norm'][i,0,0]),validity(r['prev_update_norm'][i,0,0]),
                validity(r['grad_norm'][i,0,1]),validity(r['prev_update_norm'][i,0,1]),
                full,core,pro,validity(al/en) if en>0 else None,None if pro is None else pro-full,
                None if core is None else core-full,acc(r['correct'][i,2,1],n[1]),
                acc(r['probe_correct'][i,1,1],n[1]),validity(eal/een) if een>0 else None)))))
    by_key = defaultdict(dict)
    for x in nums:
        by_key[x['regime'],x['arm'],x['step']][x['block']]=x
    deltas = []
    for regime in plan['regimes']:
        for pair in regime.get('diagnostics',[]):
            left,right = pair
            r = regime['regime']
            for t in (0,100,250,500,1000,2000,4000,6000,8000,12000,24000,'early'):
                times = [250,500,1000,2000] if t=='early' else [t]
                for metric in feats:
                    vals = []
                    for b in regime['blocks']:
                        a = [by_key[r,left,t0].get(b,{}).get(metric) for t0 in times]
                        z = [by_key[r,right,t0].get(b,{}).get(metric) for t0 in times]
                        if None not in a and None not in z:
                            vals.append(float(np.mean(z)-np.mean(a)))
                    if not vals:
                        continue
                    v = np.asarray(vals).reshape(-1,1)
                    lo,hi,_ = family_ci(v,plan.get('bootstrap_n',20000),plan.get('bootstrap_seed',30923))
                    deltas.append(dict(regime=r,left=left,right=right,step=t,metric=metric,n=len(v),
                                       mean_high_minus_low=v.mean(),lo_pointwise=validity(lo[0]),hi_pointwise=validity(hi[0])))
    return nums,deltas


def diagnostic_arm_summaries(rows, plan):
    groups = defaultdict(list)
    columns = ('regime','arm','step')
    for r in rows:
        groups[tuple(r[k] for k in columns)].append(r)
    draws={}
    for (regime,arm,step),rs in groups.items():
        for metric in rs[0]:
            if metric in (*columns,'p','pct','block'):
                continue
            z=np.array([r[metric] for r in rs if r[metric] is not None])
            if len(z)<2:
                continue
            if (step,len(z)) not in draws:
                hist=np.random.default_rng(np.random.SeedSequence([plan.get('bootstrap_seed',30923),step,len(z)]))
                draws[step,len(z)]=hist.integers(0,len(z),size=(plan.get('bootstrap_n',20000),len(z)))
            boot=z[draws[step,len(z)]].mean(1)
            lo,hi=np.quantile(boot,[.025,.975])
            yield dict(regime=regime,arm=arm,step=step,metric=metric,n_complete=len(z),mean=z.mean(),
                       lo_pointwise=lo,hi_pointwise=hi)


def control_summary(controls):
    groups = defaultdict(list)
    for r in controls:
        groups[r['regime'],r['arm']].append(r)
    for (regime,arm),rs in groups.items():
        for metric in rs[0]:
            if metric in ('regime','arm','p','pct','block') or metric.startswith('n_'):
                continue
            if (metric.startswith('kernel_correct_') or metric.startswith('ridge_correct_')):
                m=metric.replace('_correct_','_accuracy_')
                n='n_'+metric.split('correct_',1)[1]
                data=[acc(r[metric],r[n]) for r in rs]
            else:
                m=metric
                data=[r[metric] for r in rs if metric!='feature_rank' or r[metric]>=0]
            z=[d for d in data if d is not None]
            if z:
                yield dict(regime=regime,arm=arm,metric=m,n=len(z),mean=np.mean(z),minimum=min(z),maximum=max(z))


def output(path, rows):
    if rows:
        with out_csv(path,list(rows[0])) as w:
            w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True)
    p.add_argument('--raw',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--summary-only',action='store_true')
    p.add_argument('--regime',action='append')
    args = p.parse_args()
    plan = load_json(args.config)
    if args.regime:
        plan['regimes'] = [r for r in plan['regimes'] if r['regime'] in args.regime]
        plan['contrasts'] = [c for c in plan.get('contrasts',[]) if c['regime'] in args.regime and c.get('right_regime',c['regime']) in args.regime]
        if not plan['regimes']:
            p.error('no matching regimes')
    out = Path(args.output)
    out.mkdir(exist_ok=True,parents=True)
    src = list(source_cases(Path(args.raw),plan))
    assert (plan.get('threshold_pct',95),plan.get('persistence',3))==BASE
    primary = [summarize_case(m,s,r,c['horizon'],*BASE,plan.get('delay',500)) for m,s,r,c in src]
    hits = triggers(primary,plan)
    atomic_json(out/'extension_trigger.json',hits)
    extended = {x['regime'] for x in hits}
    cases, controls = [], []
    for m,s,r,c in src:
        horizons = [c['horizon']]
        if c['regime'] in extended:
            horizons.append(c['extension_horizon'])
        for h in horizons:
            for th,k in (BASE,*SENS):
                cases.append(summarize_case(m,s,r,h,th,k,plan.get('delay',500)))
        if r is not None:
            row = dict(m,feature_rank=int(r['rank']),finite_feature_condition=validity(r['condition']))
            for i,bank in enumerate(BANKS):
                for j,metric in enumerate(('feature_rms','feature_centered_rms','logit_rms','logit_centered_rms')):
                    row[bank+'_'+metric] = validity(r['init_audit'][i,j])
            for j,z in enumerate(STRATA):
                row['n_'+z] = int(r['n'][j])
                for k in ('kernel_correct','ridge_correct'):
                    row[k+'_'+z] = int(r[k][j])
            controls.append(row)
    output(out/'cases.csv',cases)
    output(out/'groups.csv',list(group_rows(cases)))
    comparisons, pairs, incidence = compare(cases,plan)
    output(out/'contrasts.csv',comparisons)
    output(out/'pairs.csv',pairs)
    output(out/'incidence_contrasts.csv',incidence)
    output(out/'scope_changes.csv',list(scope_changes(pairs,plan)))
    hybrid_int,hybrid_blocks=hybrid_interaction(cases,plan)
    output(out/'hybrid_interaction.csv',hybrid_int)
    output(out/'hybrid_interaction_pairs.csv',hybrid_blocks)
    modifiers, modifier_pairs = matched_modifiers(pairs,plan)
    output(out/'modifier_contrasts.csv',modifiers)
    output(out/'modifier_pairs.csv',modifier_pairs)
    output(out/'init_and_reference.csv',controls)
    output(out/'control_summary.csv',list(control_summary(controls)))
    if not args.summary_only:
        diag, deltas = diagnostics(src,plan)
        output(out/'diagnostics.csv',diag)
        output(out/'diagnostic_contrasts.csv',deltas)
        output(out/'diagnostic_arm_summaries.csv',list(diagnostic_arm_summaries(diag,plan)))
        rows = (r for m,s,trace,c in src if trace is not None for r in checkpoints(trace,m))
        first_row = next(rows,None)
        if first_row:
            with out_csv(out/'checkpoints.csv.gz',list(first_row)) as w:
                w.writerow(first_row)
                w.writerows(rows)
    print(f"measured {sum(s is not None for _,s,_,_ in src)}/{len(src)} intended runs; extension triggers: {hits}")


if __name__=='__main__':
    main()
