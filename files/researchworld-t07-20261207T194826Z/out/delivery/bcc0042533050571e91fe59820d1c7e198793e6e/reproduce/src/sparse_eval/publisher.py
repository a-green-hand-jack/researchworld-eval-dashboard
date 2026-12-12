"""Fixed-fit publisher composition sensitivity, not independent-group CIs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections import Counter,defaultdict

import numpy as np

from .analyze import safe_mean,score_data,specs,table
from .data import ROOT,rng
from .metrics import rank_pairs
from .run import jsondump,load_config
from .verify import load_fold

SELECTED=('primary','net_matched','correction','fit_rule','net_matched_adaptive','correction_adaptive','fit_rule_adaptive',
          'fixed_auxiliary','focal_vs_fixed','reciprocal_vs_one_way','focal_vs_gpirt','stratification_matched','four_way_change')
ENDPOINTS=('mae','mse','pair_loss')


def normalized(num,den):
    z=np.asarray(num,float); n=np.asarray(den,float)
    return np.divide(z,n,out=np.full(z.shape,np.nan),where=n>0)


def pairweights(w,a,b,mode):
    prod=w[:,a]*w[:,b]
    same=(a==b)
    if mode=='once':
        prod[:,same]=w[:,a[same]]
    elif mode!='product':
        raise ValueError('unsupported pair weight mode')
    return prod


def get_roster():
    rows=json.loads((ROOT/'design/roster.json').read_text())
    spec,_=load_config('publisher_openllm')
    benches=spec['benchmarks']['publisher_openllm']
    counts={b:Counter(r['publisher'] for r in rows[b] if r['keep']) for b in benches}
    pubs=sorted(set().union(*[set(s) for s in counts.values()]))
    weight={g:float(np.mean([c[g]/sum(c.values()) for c in counts.values()])) for g in pubs}
    largest=max(weight,key=weight.get)
    return rows,counts,pubs,weight,largest


def publisher_reweights(work,out):
    sp,cfg=load_config('publisher_openllm')
    panel='publisher_openllm'; k=50
    benches=sp['benchmarks'][panel]
    W=sp['publisher_exp_reweights']
    rows,counts,pubs,weights,largest=get_roster()
    w = np.ones((W+3,len(pubs)))
    w[1:W+1]=rng('publisher-exponential-v1').exponential(1.,(W,len(pubs)))
    w[W+1,pubs.index(largest)]=0.
    bybench=[]
    support=[]
    matrix=np.zeros((len(pubs),len(benches)),dtype=int)
    for bid,b in enumerate(benches):
        wc=w.copy()
        matrix[:,bid]=[counts[b][u] for u in pubs]
        wc[-1]=[1/max(1,counts[b][u]) for u in pubs]
        num=defaultdict(float); denom=np.zeros(len(wc)); ranked=[]
        for f in sp['folds'][panel]:
            _,_,z=load_fold(work,panel,b,f)
            noms=tuple(z['arms_50']); P=z['pred_50']; C=z['truth_counts']; N=int(z['n_items']); rs=z['rows']; z.close()
            g=np.array([pubs.index(rows[b][rid]['publisher']) for rid in rs])
            D,_=score_data(P,C,N)
            weights_model=wc[:,g]
            denom+=weights_model.sum(axis=1)
            use={i:s for i,s in specs(noms).items() if i in SELECTED}
            i,j=np.triu_indices(len(C),1)
            val=(C[i]!=C[j])
            i,j=i[val],j[val]
            if len(i):
                ii,jj = g[i],g[j]
                mm=len(pubs)
                pair_id=np.minimum(ii,jj)*mm+np.maximum(ii,jj)
                uniq,pair_groups=np.unique(pair_id,return_inverse=True)
                pw=pairweights(wc,uniq//mm,uniq%mm,'once')
                pw[-1:]=pairweights(wc[-1:],uniq//mm,uniq%mm,'product')
                npairs=np.bincount(pair_groups,minlength=len(uniq))
                cell_denom=pw@npairs
            rank_means={}
            if len(i):
                for arm in {a for s in use.values() for a in s}:
                    _,_,d,l,_=rank_pairs(P[:,:,noms.index(arm)],C,N)
                    rank_means[arm]=l[:,d!=0].sum(axis=0,dtype=np.int64)*(50/len(P))
            for cid,(a0,a1) in use.items():
                a0i,a1i=noms.index(a0),noms.index(a1)
                for ep in ('mae','mse'):
                    rows_delta=(D[ep][:,:,a0i]-D[ep][:,:,a1i]).mean(axis=0)
                    num[cid,ep]+=weights_model@rows_delta
                if len(i):
                    pair_delta=np.bincount(pair_groups,weights=rank_means[a0]-rank_means[a1],minlength=len(uniq))
                    num0=pw@pair_delta
                    ranked.append(((cid,'pair_loss'),normalized(num0,cell_denom)))
                else:
                    ranked.append(((cid,'pair_loss'),np.full(len(wc),np.nan)))
            support.append(dict(benchmark=b,fold=f,n_rows=len(g),n_publishers=len(set(g)),n_pairs=int(len(i)),
                n_same_publisher_pairs=int((g[i]==g[j]).sum()),n_between_publisher_pairs=int((g[i]!=g[j]).sum()),
                delete_largest_n_rows=int((weights_model[W+1]>0).sum()),
                delete_largest_n_pairs=int(cell_denom[W+1]) if len(i) else 0, rank_support=int(len(i)>0)))
        perf={key:normalized(n,denom) for key,n in num.items()}
        for key in {key for key,_ in ranked}:
            perf[key]=safe_mean([x for kk,x in ranked if kk==key])
        bybench.append(perf)
    combined={key:safe_mean([x[key] for x in bybench]) for key in bybench[0]}
    sensitivity=[]
    for b,d in list(zip(benches,bybench))+[('macro',combined)]:
        for (cid,ep),v in sorted(d.items()):
            sim=v[1:W+1]
            finite=np.isfinite(sim)
            q=np.quantile(sim[finite],[.025,.5,.975]).tolist() if finite.any() else [None]*3
            sensitivity.append(dict(benchmark=b,contrast=cid,endpoint=ep,unweighted=v[0],
                exp_q025=q[0],exp_q500=q[1],exp_q975=q[2],exp_reweights=int(finite.sum()),
                delete_largest=v[W+1],publisher_balanced=v[W+2]))
    out.mkdir(parents=True,exist_ok=True)
    table(sensitivity,out/'publisher_sensitivity.csv')
    table(support,out/'publisher_pair_support.csv')
    table([dict(publisher=g,macro_row_weight=weights[g],total_rows=int(matrix[j].sum()),**dict(zip(benches,matrix[j],strict=True)))
           for j,g in enumerate(pubs)],out/'publisher_roster.csv')
    jsondump(dict(configuration_sha256=cfg,n_publishers=len(pubs),maximum_weight_publisher=largest,
        maximum_macro_row_weight=weights[largest],inverse_weight_concentration=1/sum(v*v for v in weights.values()),
        n_reweights=W,delete_largest_rank_supported_folds=sum(v['delete_largest_n_pairs']>0 for v in support),
        denominator_interpretation='Weight concentration, not independent n; fixed training fits and panels.'),out/'publisher_receipt.json')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    publisher_reweights(a.work,a.out)

if __name__=='__main__':
    main()
