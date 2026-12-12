#!/usr/bin/env python3
"""Paired finite mean-minus-median breadth differences in two preselected groups."""
import pandas as pd
from audit import INF

hist=[];summary=[];per=[]
for board,cap,group in [('helm',50000,'matched'),('openllm',200000,'all')]:
    entrants=pd.read_csv(f'results/{board}_entrants.csv')
    cases=pd.read_csv(f'results/{board}_cases.csv')
    chosen=cases[(cases.cap_lattice==cap)&cases.rule.isin(['mean','median'])]
    wide=chosen.pivot(index='index',columns='rule',values='k').join(entrants)
    if group=='matched':wide=wide[wide.matched]
    assert (wide[['mean','median']]>=0).all().all(), 'unresolved cases require a separate category'
    both=wide[(wide['mean']<INF)&(wide['median']<INF)].copy()
    both['difference']=both['mean']-both['median']
    for idx,r in both.iterrows():per.append((board,cap,group,idx,r['id'],int(r['mean']),int(r['median']),int(r['difference'])))
    for k,n in both.difference.value_counts().sort_index().items():hist.append((board,cap,group,int(k),int(n)))
    s=both.difference
    summary.append((board,cap,group,len(wide),len(both),float(s.median()),int(s.min()),int(s.max()),int((s>0).sum()),int((s==0).sum()),int((s<0).sum())))
pd.DataFrame(per,columns=['board','cap_lattice','group','index','id','k_mean','k_median','mean_minus_median']).to_csv('results/breadth_gaps_cases.csv',index=False)
pd.DataFrame(hist,columns=['board','cap_lattice','group','mean_minus_median','n']).to_csv('results/breadth_gaps_histogram.csv',index=False)
a=pd.DataFrame(summary,columns=['board','cap_lattice','group','n_group','n_both_finite','median_difference','min_difference','max_difference','median_needs_fewer','finite_ties','mean_needs_fewer']);a.to_csv('results/breadth_gaps_summary.csv',index=False);print(a.to_string(index=False))
