"""Optimized two-point lower bound using only exposure probabilities and the design."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from study.graphs import graph, partition, support
from study.sim import cases, rng, N_MAIN, BETA, SIGMA, features, bases, svd_fit


def optimum(p, gamma=.8):
    """Sort by marginal probability, then optimize the prefix length (incl. empty)."""
    order = np.argsort(p, kind='stable')
    risk = np.arange(1,len(p)+1)/len(p)*gamma/2 * np.sqrt(np.maximum(0,1-np.cumsum(p[order])))
    j = int(np.argmax(risk))
    return order[:j+1] if risk[j] > 0 else order[:0], risk[j]


def one(args):
    (kind,nn,dd,gi), data = args
    gid = ['regular','ba','ws','sbm','diffuse','snap','stanford'].index(kind)
    gseed = int(rng(0,gid,nn,dd,gi).integers(2**30))
    g, a = graph(kind,nn,dd,gseed,data)
    d = np.asarray(a.sum(axis=1))
    phys = partition(g,gseed)
    rows, runs, challenge = [], [], []
    x = rng(2,gseed).standard_normal(len(g)); wx = (a@x)/d
    v = np.tanh(np.log(d/d.mean())); v -= v.mean()
    zeros, ones = np.zeros(len(g)), np.ones(len(g))
    base_cols = bases(v,False)
    contrast = (features(ones,ones,ones,x,wx,v)-features(zeros,zeros,zeros,x,wx,v)).mean(axis=0)
    for did,(name,groups) in enumerate((('individual',np.arange(len(g))),('aligned',phys),
                                         ('shuffled',rng(1,gseed).permutation(phys)))):
        _,_,_,_,p = support(a,groups)
        ix, lower = optimum(p)
        if did == 0:
            # Fix the masked response across designs using the individual-design probabilities.
            mask = np.zeros(len(g)); mask[ix] = 1.
        key = dict(kind=kind,n_target=nn,d_target=dd,graph_index=gi,graph_seed=gseed,n=len(g),design=name)
        rows.append(dict(key, mass=len(ix)/len(g), mean_selected_degree=d[ix].mean() if len(ix) else np.nan,
                         sum_prob=p[ix].sum(), tau_gap=.8*len(ix)/len(g), max_rmse_bound=lower,
                         allnode_bound=.4*np.sqrt(max(0,1-p.sum())), allnode_sum_prob=p.sum()))
        for rep in range(N_MAIN):
            ar = rng(3,gseed,rep,did)
            zz = ar.integers(0,2,(2,groups.max()+1))[0,groups]
            s = (a@zz)/d
            hits = s>.8
            visible = bool(np.any(mask*hits))
            runs.append(dict(key,rep=rep,found=bool(hits[ix].any()),full_found=bool(hits.any()),
                             found_fixed_mask=visible))
            if kind not in ('snap','stanford'):
                continue
            baseline = .4*x+.3*wx+BETA*zz + SIGMA*rng(4,gseed,rep).standard_normal(len(g))
            hinge = mask*np.maximum(s-.8,0)
            ymask = baseline+4*hinge
            X = features(zz,s,(a@s)/d,x,wx,v)
            for method in ('linear','cubic','rich1','masked_oracle'):
                if method == 'masked_oracle':
                    cols = base_cols['linear']
                    matrix = np.column_stack((X[:,cols],hinge))
                    c = np.r_[contrast[cols],.2*mask.mean()]
                else:
                    cols = base_cols[method]; matrix=X[:,cols]; c=contrast[cols]
                fit = svd_fit(matrix,c)
                for mech,y,tau in (('null',baseline,BETA),('masked',ymask,BETA+.8*mask.mean())):
                    challenge.append(dict(key,rep=rep,mech=mech,tau=tau,method=method,gamma=.8,rho=0.,
                                          estimate=np.nan if fit is None else fit[2]@y))
    return rows,runs,challenge


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--data', default='data')
    cli.add_argument('--output', required=True)
    cli.add_argument('--workers',type=int,default=1)
    args=cli.parse_args()
    out=Path(args.output)
    out.mkdir(exist_ok=True,parents=True)
    settings = [s for s in cases('main') if s[0]!='regular' or s[1]==3072]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        items=list(pool.map(one,[(spec,args.data) for spec in settings]))
    for j,name in enumerate(('bounds.csv','bound_draws.csv.gz','challenge.csv.gz')):
        pd.DataFrame([r for rec in items for r in rec[j]]).to_csv(out/name,index=False)


if __name__=='__main__':
    main()
