"""Reconstruct sampled outer-case predictions independently from saved panels and training sets."""
import sys,numpy as np,pandas as pd
from pathlib import Path
from experiment import load,folds,rng,fit,predict

def main(which):
 X,names,groups,tasks=load(which); N=len(X); b=folds(groups,5,'outer-'+which); perm=rng(which,'rows').permutation(N); rowfold=np.empty(N,int); sizes=np.bincount(b,minlength=5); start=0
 for f,n in enumerate(sizes): rowfold[perm[start:start+n]]=f; start+=n
 minimum=min(N-sizes); panel=pd.read_csv(Path('outputs')/which/'panels.csv').fillna(''); checks=0
 for scheme,foldid in [('blocked',b),('row',rowfold)]:
  d=pd.read_parquet(Path('outputs')/which/f'cases_{scheme}.parquet'); sample=d.sample(n=min(1000,len(d)),random_state=17)
  for (f,rotation,method,k),dd in sample.groupby(['fold','rotation','method','k']):
   pool=np.where(foldid!=f)[0]; train=np.sort(rng(which,scheme,f,'subsample').choice(pool,minimum,replace=False)); mod=fit(X[train]); p=panel[(panel.scheme==scheme)&(panel.fold==f)&(panel.rotation==rotation)&(panel.method==method)&(panel.k==k)].iloc[0]; S=[np.where(tasks==s)[0][0] for s in p.panel.split('|') if s];
   for row in dd.itertuples():
    assert foldid[row.row]==f and row.row not in train and np.isclose(X[row.row,row.task],row.truth)
    assert row.returned==np.isfinite(X[row.row,S]).sum() and row.siblings==(groups[train]==groups[row.row]).sum()
    z=predict(X[[row.row]],mod,S,[row.task])[0,0]; assert abs(row.prediction-z)<1e-12
    checks+=1
 print(which,'independently reconstructed cases',checks)
if __name__=='__main__': main(sys.argv[1])
