"""Fixed-target centrality and correlation-cover panels with shared covariance decoder."""
import sys,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def paths(model,A,T,K):
 _,C=model; sd=np.sqrt(np.diag(C)); corr=np.abs(C/np.outer(sd,sd)); central=sorted(A,key=lambda j:(-np.mean(corr[j,T]),j))[:K]; cover=[]; current=np.zeros(len(T))
 for _ in range(K):
  j=min((j for j in A if j not in cover),key=lambda j:(-np.maximum(current,corr[j,T]).mean(),j)); cover.append(j); current=np.maximum(current,corr[j,T])
 return {'centrality':central,'correlation_cover':cover}

def main(which):
 X,names,groups,tasks=e.load(which); N,P=X.shape; b=e.folds(groups,5,'outer-'+which); sizes=np.bincount(b,minlength=5); m=N-max(sizes); K=4 if which=='mteb' else 2; rows=[]; panels=[]
 for f in range(5):
  test=np.where(b==f)[0]; pool=np.where(b!=f)[0]; train=np.sort(e.rng(which,'blocked',f,'subsample').choice(pool,m,replace=False)); mod=e.fit(X[train]);
  for rot in range(2):
   perm=e.rng(which,'partition',rot).permutation(P); A=sorted(perm[:P//2]); T=sorted(perm[P//2:])
   for method,S in paths(mod,A,T,K).items():
    pred=e.predict(X[test],mod,S,T); panels.append((f,rot,method,'|'.join(tasks[S])))
    for a,i in enumerate(test):
     for j,t in enumerate(T):
      if np.isfinite(X[i,t]): rows.append((f,rot,method,int(i),groups[i],int(t),float(X[i,t]),float(pred[a,j])))
 out=Path('outputs')/which; d=pd.DataFrame(rows,columns=['fold','rotation','method','row','group','task','truth','prediction']); d.to_parquet(out/'selector_cases.parquet',index=False); pd.DataFrame(panels,columns=['fold','rotation','method','panel']).to_csv(out/'selector_panels.csv',index=False); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['method','group','row','rotation'],as_index=False).ae.mean().groupby(['method','group','row'],as_index=False).ae.mean(); g=r.groupby(['method','group'],as_index=False).ae.mean(); g.to_csv(out/'selector_families.csv',index=False); print(which,g.groupby('method').ae.mean().to_dict())
if __name__=='__main__':main(sys.argv[1])
