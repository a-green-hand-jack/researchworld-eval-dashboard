"""Post-score only: exact within-remnant residual moments, on the 32 locked diagnostic draws."""
from __future__ import annotations

import argparse
from pathlib import Path
import json

import numpy as np

from .analyze import table
from .data import ROOT,folds,load_base,seed
from .methods import Draw,features,target_predictor
from .run import load_config
from .verify import load_fold


def directional_residuals(g,y,d,train,q):
    """Mean across rows, retaining stratum contributions for design variance checks."""
    n=y.shape[1]
    out=[]
    for h,a,b in zip(d.strata,d.offsets[:-1],d.offsets[1:]):
        t=train[(a<=train)&(train<b)]
        qh=q[(a<=q)&(q<b)]
        rest=np.setdiff1d(h,d.ids[t])
        if len(rest)<=1:
            raise ValueError('unexpected unsupported remnant covariance')
        yt=y[:,rest]
        gt=np.broadcast_to(g,y.shape)[:,rest]
        yv=yt.var(axis=1,ddof=1)
        gv=gt.var(axis=1,ddof=1)
        cv=((yt-yt.mean(axis=1,keepdims=True))*(gt-gt.mean(axis=1,keepdims=True))).sum(axis=1)/(len(rest)-1)
        rv=(yt-gt).var(axis=1,ddof=1)
        np.testing.assert_allclose(rv,yv+gv-2*cv,atol=2e-14,rtol=0.)
        multiplier=(len(rest)/n)**2*(1-len(qh)/len(rest))/len(qh)
        out.append([len(rest),len(qh),*[(100**2*v.mean()) for v in (yv,gv,cv,rv)],100**2*multiplier*rv.mean()])
    return np.asarray(out)


def residual_diagnostics(work,data,out):
    sp,_=load_config('publisher_openllm')
    panel='publisher_openllm'
    R=sp['diagnostic_panel_count']
    roster=json.loads((ROOT/'design/roster.json').read_text())
    recs=[]
    for b in sp['benchmarks'][panel]:
        mat=load_base(data,b)
        for f in sp['folds'][panel]:
            _,a,z=load_fold(work,panel,b,f)
            train,test=folds(roster[b],panel,f)
            source=mat[[r['raw_row'] for r in train]]
            truth=mat[[r['raw_row'] for r in test]]
            ftr=features(source,seed(panel,b,f,'focal-features')%2**32)
            setting=a['selected']['focal']['50'][0]
            dd=z['panels_50'][:R,0]; nh=tuple(z['strat_alloc_50']); z.close()
            assert len(dd)==R
            acc={}
            for rr,ids in enumerate(dd):
                d=Draw(ids,ftr.strata,nh)
                lr=d.parts()
                y=truth[:,ids]
                for direction,(t,q) in enumerate((lr,lr[::-1])):
                    for mode,alpha,lam in [('tuned',setting['alpha'],setting['lam']),('adaptive',setting['adaptive_alpha'],1.),('fixed',1.,0.)]:
                        if lam:
                            pred=lam*target_predictor(ftr,d,y,t,alpha)+(1-lam)*ftr.mu
                        else:
                            pred=ftr.mu
                        mom=directional_residuals(pred,truth,d,t,q)
                        key=(mode,direction)
                        if key not in acc:
                            acc[key]=np.zeros_like(mom)
                        acc[key]+=mom/R
            for (mode,direction),mom in acc.items():
                for h,(nr,na,vy,vg,cov,vr,vdir) in enumerate(mom):
                    recs.append(dict(benchmark=b,fold=f,n_targets=len(truth),n_diagnostic_replays=R,mode=mode,train_direction=direction,
                        stratum=h,n_remnant=int(round(nr)),n_audit=int(round(na)),remnant_y_variance_pp2=vy,
                        remnant_proxy_variance_pp2=vg,remnant_proxy_truth_covariance_pp2=cov,
                        remnant_residual_variance_pp2=vr,directional_design_variance_contribution_pp2=vdir))
    table(recs,out/'residual_moments.csv')
    macro=[]
    for mode in ('fixed','tuned','adaptive'):
        sel=[r for r in recs if r['mode']==mode]
        stats=[]
        for b in sp['benchmarks'][panel]:
            arr=[r for r in sel if r['benchmark']==b]
            bydir=[[(r['directional_design_variance_contribution_pp2'],r['n_targets']) for r in arr if r['train_direction']==d] for d in (0,1)]
            outvals=[sum(v*w for v,w in x)/sum(w for _,w in x)*4 for x in bydir]
            stats.append(dict(benchmark=b,mode=mode,conditional_design_variance_pp2=np.mean(outvals)))
        macro.extend(stats+[dict(benchmark='macro',mode=mode,conditional_design_variance_pp2=np.mean([s['conditional_design_variance_pp2'] for s in stats]))])
    table(macro,out/'residual_macro.csv')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('data',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    residual_diagnostics(a.work,a.data,a.out)

if __name__=='__main__':
    main()
