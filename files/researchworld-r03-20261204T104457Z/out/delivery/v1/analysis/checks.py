"""Analytic unit checks and labeled synthetic controls. No leaderboard outcomes read."""
import argparse
from pathlib import Path
import json

import numpy as np

from panels import (Gaussian, cvar, gain_cells, pooled_path, row_loss, transfer_path)
from splits import make_folds, matched_train, SEEDS


def unit_checks():
    rng=np.random.default_rng(44320)
    x=rng.uniform(size=(30,9))
    g=(np.arange(len(x))//3).astype(str)
    folds=make_folds(g,4,SEEDS[0])
    for mode,fold in folds.items():
        for i in np.unique(fold):
            tr=matched_train(fold,i,SEEDS[0])
            assert len(tr)==len(x)-np.bincount(folds['row']).max()
            assert not (fold[tr]==i).any()
            if mode=='blocked':
                assert not set(g[tr])&set(g[fold==i])
    x[rng.random(x.shape)<.2]=np.nan
    dec=Gaussian.fit(x)
    assert np.all(np.linalg.eigvalsh(dec.cov)>0)
    assert np.array_equal(dec.support, np.isfinite(x).astype(int).T@np.isfinite(x).astype(int))
    expected=np.broadcast_to(dec.mu,x.shape).copy()
    for i,row in enumerate(x):
        p=[j for j in [0,2,4] if np.isfinite(row[j])]
        if p:
            expected[i]+=(row[p]-dec.mu[p])@np.linalg.solve(dec.cov[np.ix_(p,p)],dec.cov[p])
    assert np.allclose(dec.predict(x,[0,2,4],clip=False),expected)
    changed=x.copy()
    changed[:,[1,3,5,6,7,8]]=rng.uniform(size=(len(x),6))
    assert np.array_equal(dec.predict(x,[0,2,4]),dec.predict(changed,[0,2,4]))
    assert np.allclose([cvar([1,2,3,4,5]),cvar([1]),cvar([1,2,3,4])],[(5+.25*4)/1.25,1,4])
    assert np.allclose(row_loss(np.array([[.5,np.nan]]),np.array([[.3,.2]])),([.2],[.04]))
    tr=[(np.flatnonzero(folds['blocked']==i),Gaussian.fit(x[matched_train(folds['blocked'],i,2)])) for i in range(4)]
    C=list(range(6)); T=np.arange(6,9)
    path,h=transfer_path(x,g,tr,C,T,3,.5)
    # Explicit exhaustive/direct predictions at each greedy step verify cached updates.
    for mode in ['common','operational']:
        t= T if mode=='common' else None
        pp,hist=transfer_path(x,g,tr,C,t,3,.5)
        for k,j in enumerate(pp):
            obj=[]
            for jj in [i for i in C if i not in pp[:k]]:
                s=pp[:k]+[jj]
                tj=T if t is not None else np.setdiff1d(np.arange(x.shape[1]),s)
                er=np.full(len(x),np.nan)
                ez=er.copy()
                for ids,d in tr:
                    er[ids]=row_loss(x[np.ix_(ids,tj)],d.predict(x[ids],s)[:,tj])[1]
                    ez[ids]=row_loss(x[np.ix_(ids,tj)],d.predict(x[ids],[])[:,tj])[1]
                d=[]
                for grp in np.unique(g):
                    take=(g==grp)&np.isfinite(ez)
                    if take.any():
                        a,b=ez[take].mean(),er[take].mean()
                        d.append((b-a)/(a+.02**2))
                obj.append((.5*np.mean(d)+.5*cvar(d),jj))
            assert j==min(obj)[1]
            assert np.isclose(hist[k]['objective'],min(obj)[0])
    rr,vals=gain_cells(dec,x,[0,2],4,T)
    assert np.array_equal(rr,np.flatnonzero(np.isfinite(x[:,[0,2,4]]).all(axis=1)))
    assert np.nanmax(np.abs(vals['realized']-vals['alignment']+vals['cost']))<1e-13
    print('unit checks passed',flush=True)


def synthetic(out):
    """Exact bounded population moments; large replay corroborates sign, not estimated for selection."""
    rng=np.random.default_rng(932731)
    n=25000
    # Independent bounded innovations; x2's second partial loading reverses in shifted environment.
    z=rng.uniform(-1,1,(n,3))
    noise=.05
    m=np.array([[.15,0,0],[.09,.15,0],[.08,.12,noise]])
    C=m@m.T/3
    dec=Gaussian(np.full(3,.5),C)
    results=[]
    for stratum,sgn in [('stationary',1),('reversed',-1)]:
        mt=m.copy(); mt[2,1]*=sgn
        x=.5+z@mt.T
        for mask in ['complete','uniform50','innovation_dependent50']:
            xx=x.copy()
            if mask=='uniform50':
                xx[rng.random(n)<.5,1]=np.nan
            if mask=='innovation_dependent50':
                xx[np.abs(z[:,1])>np.median(np.abs(z[:,1])),1]=np.nan
            rr,v=gain_cells(dec,xx,[0],1,np.array([2]))
            d=dict(environment=stratum,availability=mask,counts=int(len(rr)),total=n,
                   **{k+'_sq_pts':float(np.mean(u)*1e4) for k,u in v.items()})
            y0=dec.predict(xx,[0],clip=False)[:,2]
            y1=dec.predict(xx,[0,1],clip=False)[:,2]
            realized_full=np.mean((x[:,2]-y0)**2-(x[:,2]-y1)**2)*1e4
            assert np.isclose(realized_full,d['realized_sq_pts']*len(rr)/n,atol=1e-10)
            # Explicit population conditional squared gain: coefficient .12 for probe innovation,
            # stationary gives +.12^2 Var(z1), sign reversal gives -.0432 Var(z1).
            h=0.12
            a=(2*sgn-1)*h*h*1e4/3
            d['analytic_complete_gain_sq_pts']=a
            d['intent_to_query_gain_sq_pts']=float(realized_full)
            if mask=='complete':
                assert abs(a-d['realized_sq_pts'])<2.0
            results.append(d)
    out.mkdir(parents=True,exist_ok=True)
    (out/'synthetic.json').write_text(json.dumps(results,indent=2)+'\n')
    print('synthetic checks passed',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--out',type=Path,default=Path('outputs'))
    args=p.parse_args()
    unit_checks()
    synthetic(args.out)
