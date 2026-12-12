#!/usr/bin/env python3
"""Check held-out provenance, denominators, decoder arithmetic and case exports.

Reconstruct each scored scenario from its split, logged panel and frozen matrix.
The auditor does not use summary tables or selector-reported losses.
"""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import config as cf
from models import Covariance,Factor,nan_col,soft_factors
from run import partitions,rand_path


def close(a,b):
    np.testing.assert_allclose(a,b,atol=2e-11,rtol=2e-10)


def one(base,matrix,ds,seed,scheme):
    path=base/str(seed)/scheme
    task=pd.read_csv(path/'tasks.csv'); roster=task.task.tolist()
    rows=pd.read_csv(path/'rows.csv',keep_default_na=False).sort_values('row_id')
    active=matrix.set_index('row').loc[rows.row].reset_index()
    y=active[roster].to_numpy(float)
    groups=rows.family.to_numpy()
    assert not rows.row.duplicated().any()
    cuts=json.loads((path/'fits.json').read_text()); parts=partitions(task.type.to_numpy(),ds,cf.SPECS[ds]['rotations'])
    assert sorted(r for f in cuts for r in f['test_rows'])==list(range(len(y)))
    outer=pd.read_parquet(path/'sibling_audit.parquet').set_index('row')
    inner=pd.read_parquet(path/'inner_splits.parquet')
    hist=json.loads((path/'panels.json').read_text()); print_stats=[0,0,0,0]
    config={f['fold']:f for f in json.loads((path/'factor_tuning.json').read_text())}
    check_masks=np.random.default_rng([seed,533329]).random(y.shape)>=.40
    dense=np.isfinite(y).all(axis=1)
    case=pd.read_parquet(path/'cases.parquet')
    seek={(a['fold'],a['rotation'],a['method'],a['draw'],a['mode']):a['path'] for a in hist}
    no_targets=[]
    for f in cuts:
        k=f['fold']; tr=np.array(f['train_rows']);te=np.array(f['test_rows']); nt=f['n_train'];ne=f['n_test']
        assert set(tr).isdisjoint(te) and len(tr)==nt and len(te)==ne and set(tr)|set(te)==set(range(len(y)))
        manual_cov=Covariance.fit(y[tr])
        manual_seen=np.isfinite(y[tr]).astype(int)
        p=pd.read_csv(path/f'pair_support_{k}.csv')
        assert np.array_equal(p.n.to_numpy().reshape(len(roster),-1), manual_seen.T@manual_seen)
        if scheme=='blocked':
            assert set(groups[tr]).isdisjoint(groups[te])
        for i in te:
            exact=rows.verified_component[i]
            assert (groups[tr]==groups[i]).sum()==outer.loc[i].family_siblings
            assert (int((rows.verified_component.iloc[tr]==exact).sum()) if exact else 0)==outer.loc[i].verified_siblings
        ii=inner[inner.outer_fold.eq(k)]
        for typ in ['row','blocked']:
            i0=ii[ii.inner_scheme.eq(typ)]
            assert i0.loc[i0.partition.eq('valid'),'row'].sort_values().tolist()==sorted(tr)
            for _,d in i0.groupby('inner_fold'):
                a=d.loc[d.partition.eq('train'),'row'].to_numpy(); b=d.loc[d.partition.eq('valid'),'row'].to_numpy()
                assert set(a).isdisjoint(b) and set(a)|set(b)==set(tr)
                if typ=='blocked':
                    assert set(groups[a]).isdisjoint(groups[b])
        nf=ii.groupby(['inner_scheme','inner_fold','partition']).size().unstack('inner_scheme')
        assert nf.blocked.tolist()==nf.row.tolist()
        ee=case[case.fold.eq(k)]
        print_stats[0]+=len(ee); print_stats[1]+=1
        mm={'cov':manual_cov}
        if k in config:
            for c in config[k]['convergence']:
                if c['inner_fold']==-1:
                    u,loading,*_=soft_factors(y[tr],c['rank'],c['shrink'])
                    mm[c['decoder']]=Factor(u,loading,c['ridge'])
        for (rot,sel,draw,dec,kk,mode,condition),d in ee.groupby(
                ['rotation','method','draw','decoder','k','mode','condition'],sort=False,observed=True):
            if sel=='median':
                panel=[]
            else:
                path_mode='common' if mode=='stress' else mode
                panel=seek[k,rot,sel,draw,path_mode][:kk]
                if sel=='random':
                    a=[j for j in range(len(roster)) if rot<0 or j not in parts[rot]]
                    assert panel==rand_path(seed,int(rot),int(draw),a,int(kk))
            assert len(panel)==len(set(panel))==kk
            t=parts[rot] if mode in ('common','stress') else [j for j in range(len(roster)) if j not in panel]
            assert not set(t)&set(panel)
            use=te[dense[te]] if mode=='stress' else te
            q=y[np.ix_(use,panel)]
            if condition=='MCAR40':
                q=np.where(check_masks[np.ix_(use,panel)],q,np.nan)
            if condition=='blocked_task_type':
                q=np.where(task.type.to_numpy()[panel]!=cf.SPECS[ds]['structured_type'],q,np.nan)
            truth=y[np.ix_(use,t)]
            i,j=np.where(np.isfinite(truth))
            assert np.array_equal(d.row,use[i]) and np.array_equal(d.target,np.asarray(t)[j])
            np.testing.assert_array_equal(d.truth,truth[i,j]); assert not d.pred.isna().any()
            close(d.pred_zero,manual_cov.mu[t][j]); assert d.pred.between(0,1).all()
            have=np.isfinite(q)
            powers=np.left_shift(np.uint64(1),np.asarray(panel,dtype=np.uint64))
            assert np.array_equal(d.returned_bits,(have.astype(np.uint64)@powers)[i])
            assert np.array_equal(d.attempt_bits,np.repeat(powers.sum(dtype=np.uint64),len(d)))
            assert np.array_equal(d.n_targets,np.isfinite(truth)[i].sum(axis=1))
            assert np.array_equal(d.n_returned,have[i].sum(axis=1))
            prediction = (mm[dec].predict(q,panel,t)[i,j] if sel!='median' else nan_col(y[tr],'median')[t][j])
            close(d.pred,prediction)
            print_stats[2]+=1
        if (path/'gain.parquet').exists():
            gain=pd.read_parquet(path/'gain.parquet').query('fold == @k')
            for (rot,kk),d in gain.groupby(['rotation','k']):
                panel=seek[k,rot,'pooled',0,'common'][:kk]
                t=parts[rot]
                complete=te[np.isfinite(y[np.ix_(te,panel)]).all(axis=1)]
                i,j=np.where(np.isfinite(y[np.ix_(complete,t)]))
                assert np.array_equal(d.row,complete[i]) and np.array_equal(d.target,np.asarray(t)[j])
                z0=manual_cov.predict(y[np.ix_(complete,panel[:-1])],panel[:-1],t,clip=False)
                z1=manual_cov.predict(y[np.ix_(complete,panel)],panel,t,clip=False)
                tt=y[d.row,d.target]
                close(d.realized, (tt-z0[i,j])**2-(tt-z1[i,j])**2)
                close(d.realized,d.alignment-d.cost)
                assert d.forecast.ge(0).all() and d.cost.ge(0).all()
                print_stats[3]+=len(d)
    return dict(scheme=scheme,seed=seed,n_cases=print_stats[0],fits=print_stats[1],
                n_scenarios=print_stats[2],n_gain_cases=print_stats[3],
                train_sizes=[d['n_train'] for d in cuts])


def main():
    p=argparse.ArgumentParser();p.add_argument('--runs',type=Path,required=True); p.add_argument('--work',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dataset',choices=cf.SPECS,required=True);p.add_argument('--cohorts',nargs='+',default=['primary','broad']);a=p.parse_args()
    st=time.monotonic(); x=pd.read_parquet(a.work/f'{a.dataset}-matrix-audit.parquet'); out=[]
    for co in a.cohorts:
        for seed in (cf.SEEDS if co=='primary' else cf.SEEDS[:1]):
            v=[]
            for s in ('row','blocked'):
                d=one(a.runs/co/a.dataset,x,a.dataset,seed,s)
                v.append(d['train_sizes']);out.append(dict(dataset=a.dataset,cohort=co,**d))
                print(out[-1],flush=True)
            assert v[0]==v[1]
    a.out.parent.mkdir(exist_ok=True,parents=True)
    a.out.write_text(json.dumps(dict(audits=out,seconds=time.monotonic()-st),indent=2)+'\n')


if __name__=='__main__':
    main()
