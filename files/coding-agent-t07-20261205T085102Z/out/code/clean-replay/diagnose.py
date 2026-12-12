"""Post hoc diagnostics at budget 32, not new target panels or primary tests."""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from methods import Archive,make_strata
from run import OPEN,FOLDS,load
from summarize import csv_out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw',default='results/raw'); parser.add_argument('--data',default='upstream/data')
    parser.add_argument('--out',default='results/summary/diagnostic.csv'); args=parser.parse_args()
    rows=[]
    for d in OPEN:
        x,row,ids,_,_,_=load(args.data,d,'org'); N=x.shape[1]
        paired={'close':[], 'wide':[]}; dups=[]; n=0
        for f in range(FOLDS):
            with np.load(Path(args.raw)/f'org-{d}-{f}.npz') as z:
                src=x[np.searchsorted(row,z['train_rows'])]; test=x[np.searchsorted(row,z['target_rows'])]
                assert np.array_equal(ids[np.searchsorted(row,z['target_rows'])],z['ids'])
                fit=Archive(src); core=z['greedy_panel'][:16]
                parts,sizes,ns=make_strata(fit.order,core,16); tail=np.concatenate(parts)
                assert np.array_equal(ns,z['allocation_audited_32'])
                norm=lambda yy: [part-part.mean(axis=1,keepdims=True) for part in np.split(yy,np.cumsum(sizes)[:-1],axis=1)]
                p=fit.aux(core,test[:,core].astype(float),tail)
                B=norm(test[:,tail]); A=norm(test[:,tail]-p)
                a,b=np.triu_indices(len(test),k=1)
                dd=np.abs(test.sum(axis=1,dtype=int)[a]-test.sum(axis=1,dtype=int)[b])/N
                def pairvar(parts):
                    V=sum((s/N)**2*(1-j/s)/j/(s-1)*(P@P.T) for s,j,P in zip(sizes,ns,parts))
                    return V[a,a]+V[b,b]-2*V[a,b]
                V=np.stack([pairvar(B),pairvar(A)],axis=1)
                for name,mask in [('close',(dd>0)&(dd<.01)),('wide',dd>=.01)]:
                    paired[name].append(V[mask])
                source_patterns=set(map(bytes,np.packbits(src,axis=1)))
                dups.extend(bytes(rr) in source_patterns for rr in np.packbits(test,axis=1)[test.any(axis=1)])
                n+=len(test)
        for name,ls in paired.items():
            v=np.concatenate(ls)
            rows.append(dict(protocol='org',dataset=d,budget=32,pair_group=name,pairs=len(v),targets=n,
                             nonzero_targets=len(dups),source_profile_matches=sum(dups),
                             pairvar_core_survey_pp2=1e4*v[:,0].mean(),pairvar_audited_pp2=1e4*v[:,1].mean()))
    csv_out(Path(args.out),rows)


if __name__=='__main__':
    with threadpool_limits(limits=1): main()
