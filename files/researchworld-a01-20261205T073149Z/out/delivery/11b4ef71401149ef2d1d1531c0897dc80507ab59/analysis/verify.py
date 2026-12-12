"""Independent optimization fixtures and reload/reconciliation of delivered census."""
import argparse
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import milp, Bounds, LinearConstraint

from census import ABS,BUDGET_PP,LEAD,MODES,NUM_BRACKET
from inputs import parse_helm,parse_hf
from solver import frontier


def independent_even_milp(x, a, t, k):
    # Different formulation: do not enumerate any critical values or classify edit types.
    # Variables [gain_d, selected_d, lower_cross_d, upper_cross_d, A].
    d=len(x)
    mat=[]; rhs=[]
    for i in range(d):
        row=np.zeros(4*d+1); row[i]=1; row[i+d]=-a[i]
        mat.append(row); rhs.append(0.)
        row=np.zeros(4*d+1); row[i]=-1; row[i+2*d]=1; row[-1]=1
        mat.append(row); rhs.append(1+x[i])
        row=np.zeros(4*d+1); row[i]=-1; row[i+3*d]=1; row[-1]=-1
        mat.append(row); rhs.append(1+x[i]-2*t)
    for j,coeff,limit in ((1,1,k),(2,-1,-(d//2+1)),(3,-1,-(d//2))):
        row=np.zeros(4*d+1); row[j*d:(j+1)*d]=coeff
        mat.append(row); rhs.append(limit)
    with warnings.catch_warnings():
        # SciPy forwards this HiGHS option verbatim (not a SciPy wrapper option).
        warnings.filterwarnings('ignore',message='Unrecognized options detected:.*',category=RuntimeWarning)
        r=milp(np.r_[np.ones(d), np.zeros(3*d+1)], integrality=np.r_[np.zeros(d),np.ones(3*d),0],
               bounds=Bounds(np.r_[np.zeros(4*d),max(0,2*t-1)],np.r_[a,np.ones(3*d),t]),
               constraints=LinearConstraint(mat,-np.inf,rhs),
               options={'mip_rel_gap':0., 'mip_feasibility_tolerance':1e-9})
    assert r.status in (0,2), (r.status,r.message)
    return np.inf if r.status==2 else r.fun


def test_solvers(data):
    n=0; mx=0.
    rng=np.random.default_rng(908291)
    def check(x,a,t,k):
        nonlocal n,mx
        f,w=frontier(x,a,t,1)
        ref=independent_even_milp(x,a,t,k)
        assert np.isfinite(ref)==np.isfinite(f[k]), (x,a,t,k,ref,f[k])
        if np.isfinite(ref):
            mx=max(mx,float(abs(ref-f[k])))
            assert abs(ref-f[k]) < 1e-7, (x,a,t,k,ref,f[k])
            assert np.median(x+w[k]) >= t-1e-10
        n+=1
    fixtures=[(np.array([0.,.5]),np.array([.8,.5]),.75),
              (np.array([0.,.2,.2,.2,.6,1]),np.array([.2,.2,.2,.2,.2,0]),.35),
              (np.array([.2,.2,.3,.7,.7,1.]),np.array([.1,0.,.1,0.,.1,0.]),.55),
              (np.array([0.,0.,1.,1.]),np.array([1.,1.,0.,0.]),1.),
              (np.array([.2,.2,.5,.7]),np.zeros(4),.35)]
    for x,a,t in fixtures:
        for k in range(len(x)+1): check(x,a,t,k)
    for d in (2,4,6,8,10,14):
        for j in range(18):
            x=rng.integers(0,21,d)/20
            a=np.minimum(1-x,rng.integers(0,15,d)/20)
            t=float(rng.uniform(np.median(x),np.median(x+a))) if j%3 else float(rng.integers(1,21)/20)
            check(x,a,t,int(rng.integers(0,d+1)))
    for b in (parse_hf(data),parse_helm(data)):
        x0=b.x if b.name=='hf' else b.x[:,:-1]
        desc=np.argsort(-np.mean(x0,axis=1))
        for j,q in enumerate([0,1,2,5,7,8,12,16,24,31,47,70]):
            i=desc[q]; x=x0[i]; r=np.max(np.median(np.delete(x0,i,axis=0),axis=1))+LEAD
            k=int(rng.choice([1,2,len(x)//2,len(x)]))
            a=np.minimum(1-x,[.1,.2,.4,1][j%4]); check(x,a,r,k)
    examples=[([.55,.70,.70,.70,.85],.41,(True,False)),([.61,.61,.70,.79,.79],.41,(False,True)),
              ([.46,.70,.70,.70,.70,.94],.49,(True,False)),([.535,.535,.70,.70,.865,.865],.49,(False,True))]
    for r,cap,exp in examples:
        x=np.array(r); a=np.minimum(cap,1-x)
        assert np.isclose(np.mean(x), .7) and np.isclose(np.median(x), .7)
        got=tuple(frontier(x,a,.78+LEAD,j)[0][1] <= cap for j in (0,1))
        assert got==exp
    return {'even_milp_cases':n,'max_abs_milp_cost_delta':mx,'equal_deficit_examples':len(examples),'fixture_seed':908291}


def run_replay(board,path):
    x=board.x; n,d=x.shape
    tr=pd.read_parquet(path/'targets.parquet')
    assert tr.id.tolist()==board.ids
    sx=np.sort(x,axis=1)
    r=np.stack([x.mean(1),np.median(x,axis=1),sx[:,(d+3)//4-1]],axis=1)
    # Directly remove each target, do not compute thresholds via selected maxima.
    t=np.array([np.max(np.delete(r,i,axis=0),axis=0) for i in range(n)])+LEAD
    assert np.allclose(tr[['t_mean','t_median','t_lower_quartile']],t,rtol=0,atol=1e-12)
    for j,name in enumerate(('mean','median','lower_quartile')):
        assert np.array_equal(tr['leader_'+name],np.max(r[:,j])-r[:,j]<=1e-12)
    assert np.array_equal(tr.near,np.array([np.sum(r[:,0]>e+1e-12)+1 <= (n+9)//10 for e in r[:,0]]))
    assert np.array_equal(tr.paired_median,~(tr.leader_mean|tr.leader_median))
    assert np.array_equal(tr.paired_quartile,~(tr.leader_mean|tr.leader_lower_quartile))
    assert np.allclose(tr['t_mean_median_gap'],r[:,0]+(t[:,1]-r[:,1]),rtol=0,atol=1e-12)
    assert np.allclose(tr['t_median_mean_gap'],r[:,1]+(t[:,0]-r[:,0]),rtol=0,atol=1e-12)
    assert np.array_equal(tr.valid,np.maximum(tr.t_mean_median_gap,tr.t_median_mean_gap)<=1)
    cases=pd.read_parquet(path/'cases.parquet')
    grid=pd.read_csv(path/'paired_grid.csv')
    history=pd.read_csv(path/'transitions.csv')
    minimum=pd.read_parquet(path/'min_breadth.parquet')
    labels=['neither','mean_only','other_only','both']
    combos=[('median',m) for m in MODES]+[('lower_quartile','actual')]
    assert len(cases)==n*(d+1)*len(combos)*len(ABS)
    cf=census_cases=checks=transition_checks=0
    max_point_error=max_shortfall=0.
    # For every HF cell, use all subsets of a given size to verify the no-total-cap frontier
    # without nested quotas or access to the predicted costs.
    if d<=6:
        masks=np.array([[(v>>i)&1 for i in range(d)] for v in range(1<<d)],dtype=bool)
    prev={}
    for cap_id,c in enumerate(ABS):
        z=np.load(path/f'witnesses_{cap_id}.npz')
        modes={}
        u=x+(1-x).clip(max=c)
        for cmp,mode in combos:
            a=cases[(cases.cap==c)&(cases.comparison==cmp)&(cases['mode']==mode)]
            assert len(a)==n*(d+1)
            assert not a.duplicated(['row','k']).any()
            assert np.array_equal(a['k'].to_numpy(),np.tile(np.arange(d+1),n))
            assert np.array_equal(a['id'].to_numpy(),np.repeat(tr.id.to_numpy(),d+1))
            f=a[['cost_mean','cost_other']].to_numpy().reshape(n,d+1,2).transpose(0,2,1)
            th=a[['t_mean','t_other']].to_numpy().reshape(n,d+1,2)[:,0,:]
            assert (th[:,0] == (tr.t_mean_median_gap if mode=='median_gap' else tr.t_mean)).all()
            expected_other=tr.t_lower_quartile if cmp=='lower_quartile' else (tr.t_median_mean_gap if mode=='mean_gap' else tr.t_median)
            assert (th[:,1] == expected_other).all()
            assert np.array_equal(a.above_mean,np.repeat(th[:,0]>1,d+1))
            assert np.array_equal(a.above_other,np.repeat(th[:,1]>1,d+1))
            assert np.array_equal(a.valid,np.repeat(tr.valid if cmp=='median' else np.ones(n,bool),d+1))
            assert np.array_equal(a.paired,np.repeat(tr.paired_median if cmp=='median' else tr.paired_quartile,d+1))
            assert np.array_equal(a.near,np.repeat(tr.near,d+1))
            ffin=np.isfinite(f)
            name=cmp+'_'+mode
            w=z[name+'_delta']
            assert ((w>=-1e-12)&(w<=(u-x)[:,None,None,:]+1e-12)).all()
            assert ((w>1e-12).sum(-1)<=np.arange(d+1)).all()
            assert (w[~ffin]==0).all()
            yy=x[:,None,None,:]+w
            out0=np.mean(yy[:,0],axis=-1)
            out1=np.median(yy[:,1],axis=-1) if cmp=='median' else np.sort(yy[:,1],axis=-1)[:,:,(d+3)//4-1]
            out=np.stack([out0,out1],axis=1)
            max_point_error=max(max_point_error,float(np.max(np.abs(w.sum(-1)[ffin]-f[ffin]),initial=0)))
            max_shortfall=max(max_shortfall,float(np.max((th[:,:,None]-out)[ffin],initial=0)))
            assert max_point_error < 2*d*1e-12 and max_shortfall < 4e-12
            assert np.all(f[:,:,1:]<=f[:,:,:-1]+1e-12)
            if name in prev:
                assert np.all(f<=prev[name]+1e-12)
            prev[name]=f
            if d<=6:
                ycap=np.where(masks[None,:,:],u[:,None,:],x[:,None,:])
                fmax=np.stack([ycap.mean(-1),np.median(ycap,axis=-1) if cmp=='median' else np.sort(ycap,axis=-1)[:,:,(d+3)//4-1]],axis=1)
                for k in range(d+1):
                    pos=fmax[:,:,masks.sum(1)<=k].max(axis=-1)>=th-1e-12
                    assert np.array_equal(pos,ffin[:,:,k])
            cf+=int(ffin.sum()); census_cases+=len(a)
            ff=f[:,:,None,:]
            bv=np.asarray(BUDGET_PP)
            success=ffin[:,:,None,:] & (ff<=d*bv[None,None,:,None]/100+1e-12)
            states=success[:,0].astype(np.int8)+2*success[:,1].astype(np.int8)
            if cmp=='median': modes[mode]=states
            if cmp=='median' and mode=='actual':
                for i,bp in enumerate(BUDGET_PP):
                    m=minimum[(minimum.cap==c)&(minimum.budget_avg_pp==bp)]
                    kmin=np.full((n,2),-1,dtype=int)
                    for k in range(d,-1,-1):
                        kmin[success[:,:,i,k]]=k
                    assert np.array_equal(kmin,m[['min_k_mean','min_k_median']].to_numpy())
            census_mask=tr.paired_median if cmp=='median' else tr.paired_quartile
            g=grid[(grid.cap==c)&(grid.comparison==cmp)&(grid['mode']==mode)]
            shapes=(len(BUDGET_PP),d+1)
            idx=pd.MultiIndex.from_product([BUDGET_PP,range(d+1)],names=['budget_avg_pp','k'])
            mask_by={'all':census_mask,'near':census_mask & tr.near}
            if cmp=='median': mask_by|={'valid':census_mask & tr.valid,'valid_near':census_mask & tr.valid & tr.near}
            lo,hi=z[name+'_lo'],z[name+'_hi']
            assert np.all(lo<=f+1e-12) and np.all(f<=hi+1e-12)
            low,high=[np.isfinite(q[:,:,None,:]) & (q[:,:,None,:]<=d*bv[None,None,:,None]/100+1e-12) for q in (lo,hi)]
            for key,mm in mask_by.items():
                gi=g[g.cohort==key].set_index(['budget_avg_pp','k']).reindex(idx)
                assert (gi.n==mm.sum()).all()
                for j,lbl in enumerate(labels):
                    np.testing.assert_array_equal(gi[lbl].to_numpy().reshape(shapes),(states[mm]==j).sum(0))
                np.testing.assert_array_equal(gi.ambiguous_rows.to_numpy().reshape(shapes),np.any(low[mm]!=high[mm],axis=1).sum(0))
                for k in range(d+1):
                    both=mm.to_numpy() & ffin[:,:,k].all(1)
                    gk=gi.reset_index(); gk=gk[gk.k==k]
                    assert (gk.n_finite_pairs==both.sum()).all()
                    if both.any():
                        qq=np.quantile(100*(f[both,1,k]-f[both,0,k]),[.1,.5,.9]); np.testing.assert_allclose(gk[['diff_pp_q10','diff_pp_q50','diff_pp_q90']].to_numpy(),np.tile(qq,(len(BUDGET_PP),1)),rtol=0,atol=1e-10)
                checks+=len(gi)
        # Independently reconstruct all observed transition tuples, including non-exclusive states.
        counts_hist=history[history.cap==c]
        for key,mask in {'all':tr.paired_median,'near':tr.paired_median & tr.near,'valid':tr.paired_median & tr.valid,
                         'valid_near':tr.paired_median & tr.valid & tr.near}.items():
            sub=counts_hist[counts_hist.cohort==key]
            lookup={(int(v.k),float(v.budget_avg_pp),v.actual,v.mean_gap,v.median_gap):int(v.count) for v in sub.itertuples()}
            assert (sub.n==mask.sum()).all()
            for i,bp in enumerate(BUDGET_PP):
                for k in range(d+1):
                    vec=np.array([modes[q][mask,i,k] for q in MODES]).T
                    uni,nuni=np.unique(vec,axis=0,return_counts=True)
                    for u,nn in zip(uni,nuni):
                        assert lookup.pop((k,bp,*(labels[j] for j in u)))==nn
                        transition_checks+=1
            assert len(lookup)==0
    return dict(cases=census_cases,checked_finite_witnesses=cf,checked_grid_rows=checks,
                checked_transition_rows=transition_checks,max_witness_point_error=max_point_error,max_witness_shortfall=max_shortfall)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--census',type=Path)
    a=p.parse_args(); log=test_solvers(a.data)
    if a.census:
        for b in (parse_helm(a.data),parse_hf(a.data)):
            log[b.name]=run_replay(b,a.census/b.name)
        (a.census/'verification.json').write_text(json.dumps(log,indent=2)+'\n')
    print(json.dumps(log,indent=2))


if __name__=='__main__':
    main()
