"""Unclipped final-step gain identity on identical all-returned probes and recorded target cells."""
import sys,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def main(which):
 X,names,groups,tasks=e.load(which); n=len(X); folds=e.folds(groups,5,'outer-'+which); sizes=np.bincount(folds,minlength=5); m=n-max(sizes); K=4 if which=='mteb' else 2; P=len(tasks); out=Path('outputs')/which; panels=pd.read_csv(out/'panels.csv').fillna(''); records=[]
 for f in range(5):
  test=np.where(folds==f)[0]; pool=np.where(folds!=f)[0]; train=np.sort(e.rng(which,'blocked',f,'subsample').choice(pool,m,replace=False)); model=e.fit(X[train]); mu,C=model
  for rot in range(2):
   item=panels[(panels.scheme=='blocked')&(panels.fold==f)&(panels.rotation==rot)&(panels.method=='pooled')&(panels.k==K)].iloc[0]; S=[int(np.where(tasks==t)[0][0]) for t in item.panel.split('|')]; prev=S[:-1]; j=S[-1]; perm=e.rng(which,'partition',rot).permutation(P); T=sorted(perm[P//2:]); tt=test[np.isfinite(X[np.ix_(test,S)]).all(axis=1)];
   if not len(tt): continue
   before=e.predict(X[tt],model,prev,T,False); after=e.predict(X[tt],model,S,T,False); p_j=e.predict(X[tt],model,prev,[j],False)[:,0]; residual=X[tt,j]-p_j
   if prev:
    c=C[T,j]-C[np.ix_(T,prev)]@np.linalg.solve(C[np.ix_(prev,prev)],C[prev,j]); v=C[j,j]-C[j,prev]@np.linalg.solve(C[np.ix_(prev,prev)],C[prev,j])
   else: c=C[T,j]; v=C[j,j]
   h=c/v
   for a,i in enumerate(tt):
    for b,t in enumerate(T):
     if not np.isfinite(X[i,t]): continue
     rt=X[i,t]-before[a,b]; align=2*rt*residual[a]*h[b]; cost=residual[a]**2*h[b]**2; gain=rt**2-(X[i,t]-after[a,b])**2; assert abs(gain-(align-cost))<1e-10
     records.append((f,rot,int(i),str(groups[i]),int(t),float(c[b]**2/v),float(gain),float(align),float(cost)))
 d=pd.DataFrame(records,columns=['fold','rotation','row','group','task','fitted_gain','observed_gain','alignment','cost']); d.to_parquet(out/'gain_cases.parquet',index=False)
 cols=['fitted_gain','observed_gain','alignment','cost']; a=d.groupby(['group','row','rotation'],as_index=False)[cols].mean().groupby(['group','row'],as_index=False)[cols].mean().groupby('group',as_index=False)[cols].mean(); a.to_csv(out/'gain_families.csv',index=False); print(which,len(d),'cells',len(a),'groups',a[cols].mean().to_dict())
if __name__=='__main__':main(sys.argv[1])
