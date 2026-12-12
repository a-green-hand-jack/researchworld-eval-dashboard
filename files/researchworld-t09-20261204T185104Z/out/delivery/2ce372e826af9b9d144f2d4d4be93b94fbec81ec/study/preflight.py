"""Degree-stratified exposure and OLS noise diagnostics, without using outcomes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time

import numpy as np
import pandas as pd

from study.graphs import graph, partition, support
from study.sim import N_MAIN, bases, features, rng, svd_fit


def inspect_case(args):
    kind, data = args
    gid = ('regular','ba','ws','sbm','diffuse','snap','stanford').index(kind)
    gseed = int(rng(0,gid,0,0,0).integers(2**30))
    g, a = graph(kind,0,0,gseed,data)
    d = np.asarray(a.sum(axis=1)).astype(int)
    n=len(d)
    edges=np.quantile(d,[.25,.5,.75])
    strata=np.searchsorted(edges,d,side='left')
    v=np.tanh(np.log(d/d.mean())); v-=v.mean()
    x=rng(2,gseed).standard_normal(n); wx=(a@x)/d
    phy=partition(g,gseed)
    designs={'individual':np.arange(n),'aligned':phy,'shuffled':rng(1,gseed).permutation(phy)}
    c=np.diff(np.stack([features(y,y,y,x,wx,v).mean(axis=0) for y in (np.zeros(n),np.ones(n))]),axis=0)[0]
    cols=bases(v,False)['cubic']
    support_rows, weight_rows = [], []
    for did,(design,clusters) in enumerate(designs.items()):
        _,_,p_full,_,p_tail=support(a,clusters)
        for j in range(4):
            keep=strata==j
            if not np.any(keep):
                raise ValueError(f'{kind} empty degree stratum {j+1}')
            support_rows.append(dict(kind=kind,graph_seed=gseed,design=design,stratum=j+1,n_units=int(keep.sum()),
                                     min_degree=int(d[keep].min()),max_degree=int(d[keep].max()),
                                     mean_tail_prob=p_tail[keep].mean(), median_tail_prob=np.median(p_tail[keep]),
                                     mean_full_prob=2*p_full[keep].mean()))
        for rep in range(N_MAIN):
            z=rng(3,gseed,rep,did).integers(0,2,(2,clusters.max()+1))[0,clusters].astype(float)
            s=(a@z)/d
            X=features(z,s,(a@s)/d,x,wx,v)
            sol=svd_fit(X[:,cols],c[cols])
            by_stratum=np.full(4,np.nan)
            if sol is not None:
                by_stratum=np.bincount(strata,weights=sol[2]**2,minlength=4)
            for j,sq_w in enumerate(by_stratum):
                weight_rows.append(dict(kind=kind,graph_seed=gseed,design=design,rep=rep,stratum=j+1,
                                        amp_contrib=n*sq_w,noise_share=sq_w/by_stratum.sum()))
    return support_rows,weight_rows


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--data',default='data')
    cli.add_argument('--output',required=True)
    cli.add_argument('--workers',default=1,type=int)
    args=cli.parse_args()
    out=Path(args.output);out.mkdir(exist_ok=True,parents=True)
    start=time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        res=list(pool.map(inspect_case,[(kind,args.data) for kind in ('snap','stanford')]))
    pd.DataFrame([r for item in res for r in item[0]]).to_csv(out/'strata.csv',index=False)
    weights=pd.DataFrame([r for item in res for r in item[1]])
    weights.to_parquet(out/'weight_draws.parquet',index=False,compression='zstd')
    (out/'runtime.txt').write_text(f'Workers: {args.workers}\nElapsed seconds: {time.perf_counter()-start:.2f}\n')


if __name__=='__main__':
    main()
