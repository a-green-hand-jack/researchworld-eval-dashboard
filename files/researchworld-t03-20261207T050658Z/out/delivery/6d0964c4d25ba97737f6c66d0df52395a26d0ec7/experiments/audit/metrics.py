"""Atomic scoring, group-level contrasts, and registered uncertainty calculations."""
from functools import lru_cache
import math

import numpy as np
import pandas as pd
from scipy.stats import beta

from .data import seed

DEADBAND = 1e-8
TOL = .10
DRAWS = 4096


def display(phi, k=3, signed=True):
    phi = np.asarray(phi)
    j = np.lexsort((np.arange(len(phi)), -np.abs(phi)))[:k]
    return tuple(sorted((int(i), int(np.sign(phi[i])) if abs(phi[i]) > DEADBAND else 0)
                        for i in j)) if signed else tuple(sorted(j.tolist()))


def reference(phi):
    a = np.sort(np.abs(phi))[::-1]
    s = max(a[0],.10)
    g = a[2]-a[3]
    rim, sign = g/2, max(a[2]-DEADBAND,0.)
    rho = min(rim,sign)/s
    return dict(scale=s,scale_floored=(a[0]<.10),raw_gap=g,tied=(g<=DEADBAND),rho=rho,
                radius_limit='rank' if rim < sign else 'deadband' if sign < rim else 'both',
                stratum='fragile' if rho<=.025 else 'separated' if rho>.10 else 'intermediate')


def score_cell(trials):
    """One cell, all arms. Fixed-denominator non-return and unknown truth are different."""
    refs = trials[trials.method.eq('EXACT')].set_index('case',verify_integrity=True)
    refs = {k:(np.array(r.phi), reference(r.phi), display(r.phi), display(r.phi,1), display(r.phi,signed=False))
            for k,r in refs.iterrows() if r.status=='ok'}
    approx = trials[trials.cap.gt(0)].copy().reset_index(drop=True)
    records = []
    for row in approx.itertuples(index=False):
        known, ok = row.case in refs, row.status=='ok'
        base = {'known':known,'valid':ok, 'display':None,'outcome':'invalid',
                'stratum':'unclassified','radius_limit':None,'tied':None,'scale_floored':None}
        if known:
            exact, info, t, t1, unsigned = refs[row.case]
            base.update(info)
        if not ok:
            records.append(dict(base,joint=0.,signed=0.,vector=0.,k1=0.,unsigned=0.,
                                overlap=None,e05=0.,e20=0.,mismatch=None,inside=False))
            continue
        h = row.phi
        t3 = display(h)
        base['display'] = '|'.join(f'{j}:{s}' for j,s in t3)
        if not known:
            records.append(dict(base,outcome='unknown',joint=None,signed=None,vector=None,k1=None,
                                unsigned=None,overlap=None,e05=None,e20=None,mismatch=None,inside=False))
            continue
        raw_error = np.max(np.abs(h-exact))
        e = raw_error/info['scale']
        signed, vector = t==t3, e<=TOL
        joint = signed and vector
        records.append(dict(base,raw_error=raw_error,error=e,joint=float(joint),signed=float(signed),
                            vector=float(vector),outcome='pass' if signed else 'mismatch',
                            k1=float(t1==display(h,1)),unsigned=float(unsigned==display(h,signed=False)),
                            overlap=len(set(t3)&set(t))/3,e05=float(e<=.05),e20=float(e<=.20),
                            mismatch=not signed,inside=(e<info['rho'])))
    score = pd.DataFrame(records)
    for name in ('raw_error','error','scale','raw_gap','rho'):
        if name not in score:
            score[name] = np.nan  # an entirely missing oracle still yields stable schema
    return pd.concat([approx,score],axis=1)


def matrix(frame, key, field, cases, reps):
    indices = pd.MultiIndex.from_product([cases,reps],names=['case',key])
    frame = frame.set_index(['case',key],verify_integrity=True)
    if len(frame)!=len(indices) or not indices.isin(frame.index).all():
        raise ValueError(f'Unmatched group or repeat identities ({field})')
    return frame.reindex(indices)[field].to_numpy().reshape(len(cases),len(reps))


@lru_cache(maxsize=48)
def weights(key, n):
    if n < 1:
        raise ValueError('Cannot sample zero groups')
    rng = np.random.default_rng(seed('analysis-bootstrap',key,n))
    return rng.multinomial(n,np.ones(n)/n, size=DRAWS).astype('float64') / n


def identification(lo=None,hi=None,ci_lo=None,ci_hi=None,kind=None,n=0,degenerate=False):
    f = lambda v: None if v is None or not np.isfinite(v) else float(v)
    lo,hi = f(lo),f(hi)
    bounded = lo is not None and hi is not None and not math.isclose(lo,hi,abs_tol=1e-12,rel_tol=0.)
    return {'estimate':lo if not bounded else None,'estimate_lo':lo,'estimate_hi':hi,
            'lo':f(ci_lo),'hi':f(ci_hi),'interval':kind,'n':int(n),'undefined':lo is None,
            'bounded':bounded,'degenerate':bool(degenerate)}


def bounded_success(x,axis=1):
    a = np.asarray(x,dtype='float64')
    return tuple(np.nan_to_num(a,nan=u).mean(axis=axis) for u in (0.,1.))


def halfwidth(n,alpha=.05,width=1.):
    return width * math.sqrt(math.log(2/alpha)/(2*n))


def group_mean(low,high,key,bounds=(0.,1.)):
    a,b = np.asarray(low,float),np.asarray(high,float)
    n = len(a)
    if len(b)!=n or not (np.isfinite(a).all() and np.isfinite(b).all() and np.all(a<=b+1e-12)):
        raise ValueError('Bad group-mean bounds')
    if not n:
        return identification(kind='no_eligible_groups',n=n)
    l,h = a.mean(),b.mean()
    spread_a,spread_b = np.ptp(a),np.ptp(b)
    w = weights(key,n)
    d = halfwidth(n,width=bounds[1]-bounds[0])
    lo = max(bounds[0],l-d) if spread_a<=1e-12 else np.quantile(w @ a,.025)
    hi = min(bounds[1],h+d) if spread_b<=1e-12 else np.quantile(w @ b,.975)
    return identification(l,h,min(lo,hi),max(lo,hi),
                          'pointwise_group_bootstrap_with_hoeffding_boundary' if min(spread_a,spread_b)<=1e-12
                          else 'pointwise_group_percentile',n, min(spread_a,spread_b)<=1e-12)


def paired_diff(a,b,key):
    lo,hi = a[0]-b[1],a[1]-b[0]
    return group_mean(lo,hi,key,(-1.,1.))


def group_ratio(low, high, denom,key):
    a,b,q = (np.asarray(x,float) for x in (low,high,denom))
    n = len(q)
    if not n or q.sum()==0:
        return identification(kind='no_agreement_denominator',n=n)
    l,h = a.sum()/q.sum(),b.sum()/q.sum()
    w = weights(key,n)
    den = w @ q
    ratios = [(w @ x)[den>0]/den[den>0] for x in (a,b)]
    weak = [np.ptp(x)<=1e-12 or (den==0).sum()>DRAWS*.025 for x in ratios]
    d = halfwidth(n)/q.mean()
    lo = max(0.,l-d) if weak[0] else np.quantile(ratios[0],.025)
    hi = min(1.,h+d) if weak[1] else np.quantile(ratios[1],.975)
    ans = identification(l,h,min(lo,hi),max(lo,hi),
                         'pointwise_group_ratio_bootstrap_with_hoeffding_boundary' if any(weak)
                         else 'pointwise_group_ratio_percentile',n,any(weak))
    ans['undefined_resamples'] = int((den==0).sum())
    return ans


def clopper(lo,hi,n,family):
    if n==0:
        return identification(kind='no_denominator',n=n)
    a = .05/(2*family)
    lower = 0. if lo==0 else beta.ppf(a,lo,n-lo+1)
    upper = 1. if hi==n else beta.ppf(1-a,hi+1,n-hi)
    return identification(lo/n,hi/n,lower,upper,f'working_binomial_CP_bonferroni_{family}',n)


def fixed_roster(lo,hi,n,family,denominator=None):
    den = n if denominator is None else denominator
    if n==0 or den==0:
        return identification(kind='no_denominator',n=n)
    u = halfwidth(n,alpha=.05/family)*n
    return identification(lo/den,hi/den,max(0.,(lo-u)/den),min(1.,(hi+u)/den),
                          f'fixed_roster_hoeffding_bonferroni_{family}',n)


def gap_difference(a,b,key):
    a,b = np.asarray(a,float),np.asarray(b,float)
    n = len(a)+len(b)
    if not len(a) or not len(b):
        return identification(kind='unobserved_radius_stratum',n=n)
    da,db = weights(f'{key}-fragile',len(a)) @ a,weights(f'{key}-separated',len(b)) @ b
    d = da-db
    center = float(a.mean()-b.mean())
    if np.ptp(d)<=1e-12:
        d = math.sqrt(.5*math.log(2/.05)*(1/len(a)+1/len(b)))
        return identification(center,center,max(-1.,center-d),min(1.,center+d),
                              'pointwise_stratified_hoeffding_boundary',n,True)
    lo,hi = np.quantile(d,[.025,.975])
    return identification(center,center,lo,hi,'pointwise_stratified_group_percentile',n)


def pair_counts(t,valid,signed,joint):
    """For one case: full unordered pairs; symmetrize first-run joint failure over both orientations."""
    n = len(t)
    assert n>=2
    i,j = np.triu_indices(n,1)
    agree = valid[i] & valid[j] & (t[i]==t[j])
    p,q = i[agree],j[agree]
    sa, sb = signed[p],signed[q]
    if not np.array_equal(sa,sb,equal_nan=True):
        raise AssertionError('Agreeing signed displays have different truth scores')
    f = 1-np.concatenate([joint[p],joint[q]])
    # Reference-known validity can make agreement true even when its truth remains unknown.
    swrong = np.count_nonzero(sa==0.)
    sunk = np.count_nonzero(np.isnan(sa))
    ans = {'pair_total':len(i),'pair_valid':int((valid[i]&valid[j]).sum()),'pair_agree':len(p),
           'pair_wrong':int(swrong),'pair_unknown':int(sunk),
           'oriented_joint_fail':int((f==1.).sum()),'oriented_joint_unknown':int(np.isnan(f).sum()),
           'anchor_agree':bool(agree[0]), 'anchor_unknown':bool(agree[0] and np.isnan(signed[0])),
           'anchor_wrong':bool(agree[0] and signed[0]==0.)}
    assert (i[0],j[0])==(0,1)
    return ans


def trial_support(frame):
    return {'eligible':int(frame.case.nunique()),'scheduled':len(frame),'attempted':len(frame),
            'valid':int(frame.valid.sum()),'known_groups':int(frame.loc[frame.known,'case'].nunique()),
            'valid_known':int((frame.valid&frame.known).sum()),
            'unknown_valid':int((frame.valid&~frame.known).sum()),
            'saturated':int(frame.saturated.eq(True).sum()),
            'reasons':{str(k):int(v) for k,v in frame.loc[~frame.valid,'reason'].value_counts().items()}}


def cost(frame):
    ans={}
    for field in ('wall_s','cpu_s','model_rows','model_calls','charged','unique','varying'):
        if field not in frame:
            a = np.empty(0)
        else:
            v = pd.to_numeric(frame[field],errors='coerce').to_numpy(dtype=float)
            a = v[np.isfinite(v)]
        ans[field] = {'n':len(a),'median':float(np.median(a)) if len(a) else None,
                      'p95':float(np.quantile(a,.95)) if len(a) else None,
                      'mean':float(a.mean()) if len(a) else None,
                      'min':float(a.min()) if len(a) else None,'max':float(a.max()) if len(a) else None}
    return ans
