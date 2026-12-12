#!/usr/bin/env python3
"""Six-suite upper median control, original matched cohort and full opponents."""
import numpy as np,pandas as pd
from audit import load,Q,INF

def main():
 X,ids,_=load('openllm');m=X.shape[1];assert m==6;cohort=np.flatnonzero(pd.read_csv('results/openllm_entrants.csv').matched);rec=[]
 for p in cohort:
  x=X[p];o=X[np.arange(len(X))!=p]; threshold=np.max(np.sort(o,axis=1)[:,m//2]); need=(m-m//2)-int(np.sum(x>threshold))
  for cap in [0,10000,20000,50000,100000,200000,300000,500000,1000000]:
   u=np.minimum(Q,x+cap);cand=np.flatnonzero((x<=threshold)&(u>threshold))
   if need<=0:k=0;sub=[]
   elif len(cand)<need:k=INF;sub=[]
   else:k=need;sub=cand[:need].tolist()
   if k<INF:
    y=x.copy();y[sub]=u[sub];assert np.sort(y)[m//2]>threshold and len(sub)==k
   rec.append((ids[p],p,cap,k,','.join(map(str,sub))))
 pd.DataFrame(rec,columns=['id','index','cap_lattice','k','support_indices']).to_csv('results/openllm_upper_median.csv',index=False)
if __name__=='__main__':main()
