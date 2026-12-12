"""Canonical analysis tables. Keys retain target, depths, methods and populations."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import (AUDIT_DEPTHS, CAL_DEPTHS, FIX_CASES, N_FITS, N_FIXED, NOMINAL, REF_DEPTHS,
                    cp, lower, rng)
from fitted import METHODS


def files(root,pattern):
    paths = sorted(root.glob(pattern))
    assert paths, (root,pattern)
    return pd.concat([pd.read_csv(p,low_memory=False,float_precision='round_trip') for p in paths],ignore_index=True)


def ordered(g, n, seeds='seed'):
    g = g.sort_values(seeds)
    assert g[seeds].tolist()==list(range(n))
    return g


def rate(x, name, eta=.05):
    n,k = len(x),int(np.count_nonzero(x))
    lo,hi = cp(k,n,eta)
    return {name:k/n,f'{name}_k':k,f'{name}_lo':float(lo),f'{name}_hi':float(hi)}


@lru_cache(maxsize=8)
def weights(n):
    gen = rng(2,90,n,0)
    # Each row: independent multinomial resampling of the entire seed bundle.
    return gen.multinomial(n,np.full(n,1/n),size=9999)/n


def paired_mean(v,names):
    v = np.asarray(v,dtype=float)
    if v.ndim==1:
        v = v[:,None]
    mu = v.mean(axis=0)
    lo,hi = np.quantile(weights(len(v))@v,(.025,.975),axis=0)
    return {k:float(x) for j,name in enumerate(names) for k,x in [(name,mu[j]),(name+'_lo',lo[j]),(name+'_hi',hi[j])]}


def bracket(certain,possible,name,reference=False):
    n = len(certain)
    a,b = int(np.count_nonzero(certain)),int(np.count_nonzero(possible))
    assert a<=b
    e = .0125 if reference else .025
    return {name+'_certain_k':a,name+'_possible_k':b,name+'_ambiguous_k':b-a,
            name+'_certain':a/n,name+'_possible':b/n,
            name+'_lo':float(lower(a,n,e)),name+'_hi':float(1-lower(n-b,n,e))}


def fixed_tables(run,out):
    d = files(run,'fixed-*.csv.gz')
    g = files(run,'gates-*.csv')
    g.drop_duplicates().sort_values(['case','m','n','method','delta']).to_csv(out/'gates.csv',index=False)
    if (run/'sensitivity-anchor.csv.gz').exists():
        z = files(run,'sensitivity-anchor.csv.gz')
        a = d.query('case=="strong" and m==20 and n==32000 and method=="count_lp"')
        z = z.merge(a[['seed','proxy','latent_k','hist_k']],on='seed',validate='one_to_one')
        d = pd.concat([d,z],ignore_index=True)
    rows = []
    for key,x in d.groupby(['case','world','m','n','method']):
        case,world,m,n,method = key
        x = ordered(x,20 if method=='count_lp_800' else N_FIXED)
        c,cp_ = x.latent,x.proxy
        lo,hi = x.lo,x.hi
        c_own = cp_ if method=='histogram' else c
        a,b = float(c.iloc[0]),float(cp_.iloc[0])
        sd = {'major_slack':.35 if case!='equivalence' else np.nan,
              'minor_slack':FIX_CASES[case]-.35 if case!='equivalence' else np.nan}
        width = hi-lo
        row = dict(case=case,world=world,m=m,n=n,budget=m*n,method=method,reps=len(x),latent=a,proxy=b,**sd,
                   mean_lo=lo.mean(),mean_hi=hi.mean(),mean_width=width.mean(),sd_width=width.std(),
                   **paired_mean(width,['width']))
        for k in ('under','above','unresolved'):
            row.update(rate(x.call==k,k))
        row.update(rate((lo<=c_own)&(c_own<=hi),'incl_target'))
        row.update(rate((lo<=c)&(c<=hi),'incl_latent'))
        row.update(rate((x.call=='above')&(c<=NOMINAL),'false_above_latent'))
        row.update(rate((x.call=='under')&(c>=NOMINAL),'false_under_latent'))
        row.update(rate(x.failed!=0,'failed'))
        rows.append(row)
    pd.DataFrame(rows).to_csv(out/'fixed_summary.csv',index=False)
    d0 = d.query('case=="strong" and m==20 and n==32000').pivot(index='seed',columns='method',values='call')
    anchor = []
    for lp in ('count_lp','count_lp_eta025'):
        if lp not in d0:
            continue
        for flag in ('directional','box'):
            a,b = d0[lp]=='under',d0[flag]=='under'
            p,q = rate(a&~b,'lp_only',.025),rate(b&~a,'flag_only',.025)
            anchor.append(dict(lp=lp,flag=flag,reps=len(a),both=int(np.count_nonzero(a&b)),
                               neither=int(np.count_nonzero(~a&~b)),
                               **rate(a,'lp_under'),**rate(b,'flag_under'),**p,**q,
                               difference=float((a.astype(int)-b.astype(int)).mean()),
                               difference_lo=max(-1.,p['lp_only_lo']-q['flag_only_hi']),
                               difference_hi=min(1.,p['lp_only_hi']-q['flag_only_lo'])))
    pd.DataFrame(anchor).to_csv(out/'primary_anchor.csv',index=False)
    ref = d[d.method=='count_lp_800'].merge(d[d.method=='count_lp'],on=['seed','case','world','m','n'],suffixes=('_800','_400'),validate='one_to_one')
    diff = []
    for k,x in ref.groupby('case'):
        a,b = x.lo_800-x.lo_400,x.hi_800-x.hi_400
        diff.append(dict(case=k,reps=len(x),changed_calls=int(np.count_nonzero(x.call_800!=x.call_400)),
                         endpoint_nesting_violations=int(np.count_nonzero((a<-1e-8)|(b>1e-8))),
                         min_delta_lo=a.min(),max_delta_lo=a.max(),min_delta_hi=b.min(),max_delta_hi=b.max(),
                         **paired_mean(np.column_stack((a,b,b-a)),['delta_lo','delta_hi','delta_width'])))
    pd.DataFrame(diff).to_csv(out/'lp_refinement.csv',index=False)
    fail = d[d.failed!=0].groupby(['case','world','m','n','method','min_status','negmax_status'],dropna=False).size().rename('failures').reset_index()
    fail.to_csv(out/'fixed_failures.csv',index=False)


def named_ref(x,target='latent',v_per_seed=1):
    """Conditional CI for each fit target in one named thresholded summary family."""
    if x.dgp.iloc[0]=='binary':
        return x[target].to_numpy(),x[target].to_numpy()
    n = x.ref_n.to_numpy()
    k = x.ref_k.to_numpy() if target=='latent' else np.rint(x[target].to_numpy()*n)
    return cp(k,n,.025/(len(x)*v_per_seed))


def references(run,out,dgps=('binary','smooth')):
    refs = files(run,'references-*.csv.gz').query('dgp in @dgps')
    audits = files(run,'fitted-*.csv.gz').query('dgp in @dgps')
    main_keys = ['dgp','seed','m_cal','method','group']
    assert not refs.duplicated(main_keys).any()
    n_groups = {('smooth',g) for g in ('all','s0','s1','face','off_face')}|{('binary','all')}
    assert set(zip(refs.dgp,refs.group))=={g for g in n_groups if g[0] in dgps}
    rows = []
    names = ['latent','proxy_same','gap_same','width','full','tie','outside_far','outside_near','inside_near','inside_far']
    for key,x in refs.groupby(['dgp','m_cal','method','group']):
        dgp,mcal,method,group = key
        x = ordered(x,N_FITS)
        proxy = f'proxy_{mcal}'
        l0,u0 = named_ref(x,v_per_seed=2)
        lh,uh = named_ref(x,proxy,v_per_seed=2)
        br = bracket((u0<NOMINAL)&(lh>=NOMINAL),(l0<NOMINAL)&(uh>=NOMINAL),'masked',dgp=='smooth')
        val = x.assign(proxy_same=x[proxy],gap_same=x[proxy]-x.latent)
        mc = (float(np.sqrt(np.mean(x.latent*(1-x.latent)/x.ref_n))) if dgp=='smooth' else 0.)
        mcgap = (float(np.sqrt(np.mean(((x[f'up_{mcal}']+x[f'down_{mcal}'])/x.ref_n-val.gap_same**2)/x.ref_n)))
                 if dgp=='smooth' else 0.)
        rows.append(dict(zip(['dgp','m_cal','method','group'],key),reps=len(x),
                         ref_n_min=x.ref_n.min(),ref_n_max=x.ref_n.max(),rmse_latent_ref=mc,rmse_gap_same_ref=mcgap,
                         **paired_mean(val[names],names),**br))
    pd.DataFrame(rows).to_csv(out/'reference_summary.csv',index=False)
    ds = audits.merge(refs[main_keys+['latent','ref_n','ref_k']+[f'proxy_{m}' for m in REF_DEPTHS]],on=main_keys,validate='many_to_one')
    rows = []
    for key,x in ds.groupby(['dgp','m_cal','method','group','m_audit','audit']):
        dgp,mcal,method,group,ma,au = key
        x = ordered(x,N_FITS)
        r0,r1 = named_ref(x)
        p0,p1 = named_ref(x,f'proxy_{ma}') if au=='histogram' else (r0,r1)
        h,l = x.hi.to_numpy(),x.lo.to_numpy()
        above,under = x.call=='above',x.call=='under'
        row = dict(zip(['dgp','m_cal','method','group','m_audit','audit'],key),reps=len(x),
                   audit_n_min=x.n.min(),audit_n_max=x.n.max(),
                   **paired_mean(np.column_stack((h-l,l,h)),['width','mean_lo','mean_hi']))
        for k in ('under','above','unresolved'):
            row.update(rate(x.call==k,k))
        row.update(rate(x.failed!=0,'failed'))
        for a,b,name in [((l<=r0)&(r1<=h),(l<=r1)&(r0<=h),'incl_latent'),
                         ((l<=p0)&(p1<=h),(l<=p1)&(p0<=h),'incl_target'),
                         (above&(r1<=NOMINAL),above&(r0<=NOMINAL),'false_above_latent'),
                         (under&(r0>=NOMINAL),under&(r1>=NOMINAL),'false_under_latent'),
                         (above&(r0>NOMINAL),above&(r1>NOMINAL),'correct_above_latent'),
                         (under&(r1<NOMINAL),under&(r0<NOMINAL),'correct_under_latent')]:
            row.update(bracket(a,b,name,dgp=='smooth'))
        rows.append(row)
    pd.DataFrame(rows).to_csv(out/'fitted_audit_summary.csv',index=False)
    flags = ds.loc[ds.audit.isin(['directional','box'])].copy()
    flags['width'] = flags.hi-flags.lo
    for name in ('under','above','unresolved'):
        flags[name] = (flags.call==name).astype(int)
    rows = []
    cols = ['width','under','above','unresolved']
    by = ['dgp','m_cal','method','group','m_audit']
    for key,g in flags.groupby(by):
        a = ordered(g[g.audit=='directional'],N_FITS)
        b = ordered(g[g.audit=='box'],N_FITS)
        diff = a[cols].to_numpy()-b[cols].to_numpy()
        rows.append(dict(zip(by,key),reps=len(a),audit='directional',baseline='box',
                         **paired_mean(diff,['delta_'+c for c in cols])))
    pd.DataFrame(rows).to_csv(out/'paired_audit_methods.csv',index=False)
    rows = []
    for key,x in refs.groupby(['dgp','m_cal','method','group']):
        x = ordered(x,N_FITS)
        for m in REF_DEPTHS:
            y = x[f'proxy_{m}']
            rows.append(dict(zip(['dgp','m_cal','method','group'],key),m_ref=m,reps=len(x),
                             same_protocol=int(key[1]==m),**paired_mean(np.column_stack((x.latent,y,y-x.latent)),
                                                                      ['latent','proxy','gap'])))
    pd.DataFrame(rows).to_csv(out/'depth_tagged_proxy.csv',index=False)
    rows = []
    smooth = refs[refs.dgp=='smooth']
    for key,v in smooth.groupby(['m_cal','group']):
        a = v[v.method=='tv'].sort_values('seed')
        assert list(a.seed)==list(range(N_FITS))
        for method in METHODS:
            if method=='tv':
                continue
            b = ordered(v[v.method==method],N_FITS)
            col = ['latent','width',f'proxy_{key[0]}']
            data = b[col].to_numpy()-a[col].to_numpy()
            rows.append(dict(m_cal=key[0],group=key[1],method=method,baseline='tv',reps=len(b),
                             **paired_mean(data,['delta_latent','delta_width','delta_proxy'])))
        a = ordered(v[v.method=='unscaled_max'],N_FITS)
        b = ordered(v[v.method=='scaled_max'],N_FITS)
        data = b[col].to_numpy()-a[col].to_numpy()
        rows.append(dict(m_cal=key[0],group=key[1],method='scaled_max',baseline='unscaled_max',reps=len(b),
                         **paired_mean(data,['delta_latent','delta_width','delta_proxy'])))
    for (m,method),v in smooth.groupby(['m_cal','method']):
        for a,b in [('s1','s0'),('face','off_face')]:
            av,bv = ordered(v[v.group==a],N_FITS),ordered(v[v.group==b],N_FITS)
            data = av[['latent','width',f'proxy_{m}']].to_numpy()-bv[['latent','width',f'proxy_{m}']].to_numpy()
            rows.append(dict(m_cal=m,group=a,method=method,baseline=b,reps=len(av),
                             **paired_mean(data,['delta_latent','delta_width','delta_proxy'])))
    if len(smooth):
        pd.DataFrame(rows).to_csv(out/'paired_score_and_group.csv',index=False)
    if 'binary' in dgps:
        cols = ['m_cal','method','q_mass','cal_ties','latent']
        refs.loc[refs.dgp=='binary',cols].groupby(cols).size().rename('count').reset_index().to_csv(out/'binary_fits.csv',index=False)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('run',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--part',choices=['all','fixed','fitted'],default='all')
    p.add_argument('--dgp',choices=['all','binary','smooth'],default='all',help='Restrict fitted summaries for interim checks')
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    if a.part!='fitted':
        fixed_tables(a.run,a.out)
    if a.part!='fixed':
        references(a.run,a.out,('binary','smooth') if a.dgp=='all' else (a.dgp,))


if __name__=='__main__':
    main()
