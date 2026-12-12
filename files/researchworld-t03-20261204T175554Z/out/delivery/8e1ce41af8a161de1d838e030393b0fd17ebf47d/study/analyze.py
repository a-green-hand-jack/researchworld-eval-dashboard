"""Summarize measured case-by-seed arrays; leave every cell in machine-readable tables."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta
from threadpoolctl import threadpool_limits

from data import DATA_SEED
from estimators import CAPS, RUNS

EPS = 1e-6
THRESHOLDS = (0,.01,.02,.04,.06,.08,.10,.15,.20,.30)
POLICIES = ('single', 'mean', 'confirm')
BUDGET_COLUMNS = 'dataset model method cap'.split()


def reason(vec, reference=False):
    """Largest-absolute feature (raw-column-order ties), signed; 0 = no reason."""
    ab = np.abs(vec)
    j = np.argmax(ab,axis=-1)
    top = np.take_along_axis(vec,j[...,None],axis=-1)[...,0]
    prev = np.partition(ab,-2,axis=-1)[...,-2]
    gap = np.abs(top)-prev
    code = (j+1)*np.sign(top).astype(int)
    if reference:
        code = np.where(gap <= EPS,0,code)
    return code, gap, gap/np.maximum(ab.sum(axis=-1),EPS)


def top_overlap(est, ref):
    top = np.argsort(-np.abs(est),axis=-1,kind='stable')[...,:3]
    truth = np.argsort(-np.abs(ref),axis=-1,kind='stable')[...,:3]
    return np.any(top[...,None]==truth[:,None,None,:],axis=-1).mean(axis=-1)


def correct(code, target):
    return (code == target[:,None]) & (target[:,None] != 0)


def paired_agreement(code, target):
    r = code.shape[-1]
    ii,jj = np.triu_indices(r,1)
    same = (code[:,ii] == code[:,jj]) & (code[:,ii] != 0)
    bad = same & ~correct(code[:,ii],target)
    return same.mean(axis=-1),bad.mean(axis=-1)


@lru_cache(None)
def boot_weights(dataset, n):
    r = np.random.default_rng([81955,DATA_SEED[dataset],n])
    return r.multinomial(n,np.full(n,1/n),size=2000).astype(float)


def divide(a,b):
    a,b = np.broadcast_arrays(a,b)
    return np.divide(a,b,out=np.full(a.shape,np.nan),where=(b!=0))


def interval(boot):
    return (np.nan,np.nan) if not np.any(np.isfinite(boot)) else tuple(np.nanquantile(boot,[.025,.975]))


def stats(key, numerator, weights, denominator=None):
    if denominator is None:
        v = np.mean(numerator)
        vb = weights @ numerator / len(numerator)
    else:
        v = float(divide(numerator.sum(),denominator.sum()))
        vb = divide(weights @ numerator,weights @ denominator)
    lo,hi = interval(vb)
    return {key:v,key+'_lo':lo,key+'_hi':hi}


def exact_interval(k,n):
    if n == 0:
        return (np.nan,np.nan)
    return (beta.ppf(.025,k,n-k+1) if k else 0., beta.ppf(.975,k+1,n-k) if k < n else 1.)


def first_seed(bad, accept=None):
    if accept is None:
        accept = np.ones_like(bad,dtype=bool)
    k,n = int(np.sum(bad[:,0]&accept[:,0])), int(accept[:,0].sum())
    lo,hi = exact_interval(k,n)
    return dict(first_seed_bad=k,first_seed_n=n,first_seed_rate=k/n if n else np.nan,
                first_seed_cp_lo=lo,first_seed_cp_hi=hi)


def policy_records(bb, est_full, est_half, target, cal_mask, weights, alternate=None):
    full = est_full[:,:est_full.shape[1]//2,:]
    a,b = est_half[:,::2],est_half[:,1::2]
    mean = (a.astype(float)+b)/2
    cf, _, sf = reason(full)
    cm, _, sm = reason(mean)
    ca, _, sa = reason(a)
    cb, _, sb = reason(b)
    sc = np.where((ca==cm)&(cb==cm)&(cm!=0),np.minimum(sa,sb),-np.inf)
    result, curve, deltas = [], [], []
    policy_vectors = {}
    audit = ~cal_mask
    for gate,codes,score in zip(POLICIES,(cf,cm,cm),(sf,sm,sc)):
        bad = ~correct(codes,target)
        options = []
        for threshold in THRESHOLDS:
            accept = (score>=threshold)&(codes!=0)
            cal_cov = accept[cal_mask].mean()
            cal_n = cal_cov * cal_mask.sum()
            cal_risk = float(divide((accept[cal_mask]&bad[cal_mask]).sum(),accept[cal_mask].sum()))
            if cal_n>=25 and cal_risk<=.025:
                options.append((-cal_cov,threshold))
            curve.append(dict(bb,gate=gate,threshold=threshold,cal_coverage=cal_cov,cal_wrong=cal_risk,
                              coverage=accept[audit].mean(),
                              wrong=float(divide((accept[audit]&bad[audit]).sum(),accept[audit].sum()))))
        threshold = sorted(options)[0][1] if options else np.inf
        accept = (score>=threshold)&(codes!=0)
        accepted = accept[audit].mean(axis=-1)
        bad_accept = (bad[audit]&accept[audit]).mean(axis=-1)
        picked = dict(bb,gate=gate,threshold=threshold,cal_coverage=accept[cal_mask].mean(),
                      cal_wrong=float(divide((accept[cal_mask]&bad[cal_mask]).sum(),accept[cal_mask].sum())),
                      any_accepted_cases=np.any(accept[audit],axis=-1).sum(),
                      **stats('coverage',accepted,weights),**stats('wrong',bad_accept,weights,accepted),
                      **first_seed(bad[audit],accept[audit]))
        if alternate is not None:
            alt_disagree = (codes[audit,:,None] != alternate[audit,None,:]).mean(axis=-1)
            picked.update(stats('alt_disagreement',(alt_disagree*accept[audit]).mean(axis=-1),weights,accepted))
        result.append(picked)
        policy_vectors[gate] = (bad_accept,accepted)
        if gate != 'confirm':
            policy_vectors[gate+'_ungated'] = (bad[audit].mean(axis=-1),np.ones(audit.sum()))
            result.append(dict(bb,gate=gate+'_ungated',threshold=np.nan,cal_coverage=1.,
                               cal_wrong=bad[cal_mask].mean(),any_accepted_cases=int(audit.sum()),
                               **stats('coverage',np.ones(audit.sum()),weights),
                               **stats('wrong',bad[audit].mean(axis=-1),weights),**first_seed(bad[audit])))
    for left,right in [('mean_ungated','single_ungated'),('mean','single'),('confirm','single'),('confirm','mean')]:
        la,ld = policy_vectors[left]
        ra,rd = policy_vectors[right]
        v = float(divide(la.sum(),ld.sum())-divide(ra.sum(),rd.sum()))
        lo,hi = interval(divide(weights@la,weights@ld)-divide(weights@ra,weights@rd))
        deltas.append(dict(bb,left=left,right=right,kind='policy',**stats('delta_coverage',ld-rd,weights),
                           delta_wrong=v,delta_wrong_lo=lo,delta_wrong_hi=hi))
    return result, curve, deltas


def cell_summary(metadata, data):
    ds, family = metadata['dataset'], metadata['model']
    base = dict(dataset=ds,model=family)
    runs = data['est'].astype(float)
    ref_all = data['ref']
    ref = ref_all[:,0]
    ref_reason, ref_gap, gap_scaled = reason(ref,reference=True)
    cal_mask = data['calibration']
    audit = ~cal_mask
    n = audit.sum()
    assert n==metadata['n_audit'] and cal_mask.sum()==metadata['n_cal']
    assert list(CAPS)==metadata['caps'] and runs.shape[3]==RUNS
    w = boot_weights(ds,n)
    rr = ref_reason[audit]
    r = ref[audit]
    gap = ref_gap[audit]
    gap_scaled = gap_scaled[audit]
    summary, gap_rows, gates, curves, times, contrasts = [], [], [], [], [], []
    error_vector = {}
    all_labels = reason(ref_all,reference=True)[0]
    baseline = all_labels[audit]
    swapped = baseline[:,:1]!=baseline[:,1:]
    pooled = reason(ref_all[audit].mean(axis=1),reference=True)[0] != rr
    bg = dict(base, n=int(n),
              ambiguous_cases=int((rr==0).sum()), **stats('swap',swapped.mean(axis=-1),w),
              **stats('pooled',pooled.astype(float),w),
              **{f'swap_{k+1}':swapped[:,k].mean() for k in range(swapped.shape[1])})
    for m,method in enumerate(metadata['methods']):
        for h,cap in enumerate(metadata['caps']):
            bb = dict(base,method=method,cap=cap)
            est = runs[m,h,audit]
            code = reason(est)[0]
            bad = ~correct(code,rr)
            wrong = bad.mean(axis=-1)
            error_vector[method,cap] = wrong
            reproducible, false_reproducible = paired_agreement(code,rr)
            errors = est-r[:,None,:]
            l2 = np.linalg.norm(errors,axis=-1)/np.maximum(np.linalg.norm(r,axis=-1)[:,None],EPS)
            median_re = np.median(l2,axis=-1)
            linf_cert = (np.max(np.abs(errors),axis=-1)<gap[:,None]/2)&(rr[:,None]!=0)
            assert not np.any(linf_cert & bad), (ds,family,method,cap)
            winning_index = np.argmax(np.abs(r),axis=-1)
            leader_signed = np.take_along_axis(est,winning_index[:,None,None],axis=-1)[...,0]
            sign_error = (np.sign(leader_signed)!=np.sign(rr[:,None])) & (rr[:,None]!=0)
            chosen = dict(bb,n=int(n),**stats('wrong',wrong,w),**first_seed(bad),
                          **stats('pair_agreement',reproducible,w),
                          **stats('wrong_and_agree',false_reproducible,w),
                          **stats('wrong_given_agree',false_reproducible,w,reproducible),
                          **stats('top3_overlap',top_overlap(est,r).mean(axis=-1),w),
                          **stats('signed_flip_of_ref_leader',sign_error.mean(axis=-1),w),
                          **stats('rt_margin_cert',linf_cert.mean(axis=-1),w),
                          case_wrong_fraction_ge_half=(wrong>=.5).mean(),
                          cases_unanimous_wrong=int(((reproducible==1)&(wrong==1)).sum()),
                          median_case_median_rel_l2=np.median(median_re),p90_case_median_rel_l2=np.quantile(median_re,.9),
                          avg_queries=data['queries'][m,h,audit].mean(),avg_slots=data['slots'][m,h,audit].mean(),
                          not_identified=1-data['identified'][m,h,audit].mean())
            summary.append(chosen)
            for lo,hi in [(0,.02),(.02,.1),(.1,np.inf)]:
                take = (gap_scaled>=lo)&(gap_scaled<hi)
                if take.any():
                    wg = boot_weights(ds,int(take.sum()))
                    gap_rows.append(dict(bb,gap_lo=lo,gap_hi=hi,n=take.sum(),**stats('wrong',wrong[take],wg),
                                         **stats('wrong_given_agree',false_reproducible[take],wg,reproducible[take]),
                                         **first_seed(bad[take])))
                else:
                    gap_rows.append(dict(bb,gap_lo=lo,gap_hi=hi,n=0,wrong=np.nan))
            if cap//2 in CAPS:
                p,c,diff = policy_records(bb,runs[m,h],runs[m,CAPS.index(cap//2)],ref_reason,cal_mask,w,
                                           alternate=all_labels[:,1:])
                gates += p
                curves += c
                contrasts += diff
    for cap in CAPS:
        for left,right in [('leverage','kernel'),('leverage','permutation'),('kernel10','kernel')]:
            if (left,cap) in error_vector:
                d = error_vector[left,cap]-error_vector[right,cap]
                contrasts.append(dict(base,kind='estimator',left=left,right=right,cap=cap,**stats('delta_wrong',d,w)))
    for k,gn in enumerate(('kernel','leverage','permutation','tree_exact')):
        for cap in ((*CAPS,) if k < 3 else (0,)):
            t = data['timing']
            t = t[(t[:,1]==k)&(t[:,2]==cap),3]
            if len(t):
                times.append(dict(base,method=gn,cap=cap,n_measurements=len(t),
                                  median_ms=np.median(t),p90_ms=np.quantile(t,.9),mean_ms=np.mean(t)))
    return summary, gap_rows, gates, curves, times, [bg], contrasts


def analyze(args):
    files = sorted(args.cases.glob('*.json'))
    assert len(files)==8, f'Expected eight completed cells in {args.cases}, found {len(files)}'
    by_tab = {name:[] for name in ('budget','gap','policy','risk_curves','timing','background','contrasts')}
    meta = []
    for path in files:
        m = json.loads(path.read_text())
        with np.load(path.with_suffix('.npz')) as z:
            data = dict(z)
        if data['est'].shape[3]!=RUNS:
            raise ValueError(f'Unexpected replicate count: {path}')
        meta.append(m)
        for tbl, rows in zip(by_tab.values(),cell_summary(m,data)):
            tbl.extend(rows)
    args.out.mkdir(parents=True,exist_ok=True)
    for name, rows in by_tab.items():
        pd.DataFrame(rows).to_csv(args.out/f'{name}.csv',index=False,float_format='%.9g')
    pd.DataFrame([dict(dataset=m['dataset'],model=m['model'],n=m['n'],d=len(m['features']),
                           n_train=m['n_train'],n_val=m['n_val'],n_cal=m['n_cal'],n_audit=m['n_audit'],
                           cpu_s=m['cpu_s'],wall_s=m['wall_s'],val_auroc=m['val_performance']['auroc'],
                           auroc=m['audit_performance']['auroc'],prevalence=m['audit_performance']['prevalence'],
                           auprc=m['audit_performance']['auprc'],logloss=m['audit_performance']['logloss'],
                           ref_error=max(m['tree_or_neural_reference_check_abs_max']),
                           efficiency=m['ref_efficiency_abs_max']) for m in meta]).to_csv(args.out/'models.csv',index=False)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,default=Path('results/cases'))
    p.add_argument('--out',type=Path,default=Path('results/summary'))
    with threadpool_limits(limits=1):
        analyze(p.parse_args())
