#!/usr/bin/env python3
"""Deterministic paired counts, strata, and inverse frontier classifications."""
import pandas as pd, numpy as np
from audit import Q, INF

def main(name):
    e=pd.read_csv(f'results/{name}_entrants.csv'); c=pd.read_csv(f'results/{name}_cases.csv'); p=c.pivot(index=['index','cap_lattice'],columns='rule',values='k').reset_index().merge(e,left_on='index',right_index=True)
    p['mean_rank_stratum']=pd.cut(p.mean_rank,[0,20,100,1000,np.inf],labels=['1-20','21-100','101-1000','1001+'])
    out=[]
    for cap,group in p.groupby('cap_lattice'):
        groups=[('all',group),('matched',group[group.matched])]+[(str(s),g) for s,g in group.groupby('mean_rank_stratum',observed=True)]
        for label,g in groups:
            for a,b in [('mean','median'),('mean','borda'),('median','borda')]:
                x=g[a];y=g[b]; xf=(x>=0)&(x<INF); yf=(y>=0)&(y<INF); both=xf&yf
                out.append(dict(cap_lattice=cap,group=label,rule_a=a,rule_b=b,n=len(g),a_less_b_both=int((both&(x<y)).sum()),b_less_a_both=int((both&(y<x)).sum()),finite_tie=int((both&(x==y)).sum()),a_only=int((xf&(y==INF)).sum()),b_only=int((yf&(x==INF)).sum()),joint_unreachable=int(((x==INF)&(y==INF)).sum()),unresolved=int(((x<0)|(y<0)).sum())))
    pd.DataFrame(out).to_csv(f'results/{name}_paired.csv',index=False)
    inv=pd.read_csv(f'results/{name}_inverse.csv'); rev=[]
    for (id,idx),g in inv.groupby(['id','index'],sort=False):
        a=g.mean_cap.to_numpy();b=g.median_cap.to_numpy();row={'id':id,'index':idx}
        for bound,label in [(200000,'20'),(Q,'100')]:
            caps=sorted(set([0,bound]+[int(x) for x in np.r_[a,b] if x<=bound])); kinds={}
            for cap in caps:
                ma=np.flatnonzero(a<=cap);mb=np.flatnonzero(b<=cap);ka=int(ma[0]) if len(ma) else INF;kb=int(mb[0]) if len(mb) else INF
                key='mean_less' if ka<kb else 'median_less' if kb<ka else 'finite_tie' if ka<INF else 'joint_unreachable'
                subtype=('both_finite' if ka<INF and kb<INF else 'one_unreachable') if 'less' in key else 'equal'
                kinds.setdefault(key+'_'+subtype,(cap,ka,kb))
            for key in ('mean_less_both_finite','median_less_both_finite','mean_less_one_unreachable','median_less_one_unreachable'):
                vals=kinds.get(key,(-1,-1,-1))
                for f,v in zip(('cap','Kmean','Kmedian'),vals):row[f'{key}_{f}_{label}']=v
            row['any_reversal_'+label]=any(x.startswith('mean_less') for x in kinds) and any(x.startswith('median_less') for x in kinds)
            row['both_finite_reversal_'+label]='mean_less_both_finite' in kinds and 'median_less_both_finite' in kinds
        rev.append(row)
    pd.DataFrame(rev).to_csv(f'results/{name}_reversal_class.csv',index=False)
    print(name, pd.DataFrame(rev)[['any_reversal_20','both_finite_reversal_20','any_reversal_100','both_finite_reversal_100']].sum().to_dict())
if __name__=='__main__':
    for name in ['helm','openllm']:main(name)
