"""Additional matched inner-row vs inner-group cross-fit selector control, fixed targets."""
import sys,time,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def cache(X,groups,seed,mode):
 n=min(5,len(np.unique(groups))); gf=e.folds(groups,n,seed); sizes=np.bincount(gf,minlength=n); m=len(X)-max(sizes)
 if mode=='group': f=gf
 else:
  order=e.rng(seed,'inner-row').permutation(len(X)); f=np.empty(len(X),int); start=0
  for j,count in enumerate(sizes): f[order[start:start+count]]=j; start+=count
 cache=[]
 for j in range(n):
  pool=np.where(f!=j)[0]; val=np.where(f==j)[0]
  if not len(val): continue
  train=e.rng(seed,mode,j,'inner-sample').choice(pool,m,replace=False)
  cache.append((X[val],groups[val],e.fit(X[train])))
 return cache

def pooled_family_losses(cache, panel, target):
 """Pool row-macro losses across validation folds before group normalization."""
 totals={}
 for xx,gg,mod in cache:
  y=xx[:,target]; mask=np.isfinite(y); n=mask.sum(axis=1); valid=n>0
  before=e.predict(xx,mod,[],target); after=e.predict(xx,mod,panel,target)
  base=np.divide(np.where(mask,(y-before)**2,0).sum(axis=1),n,out=np.zeros(len(n)),where=valid)
  cand=np.divide(np.where(mask,(y-after)**2,0).sum(axis=1),n,out=np.zeros(len(n)),where=valid)
  for g,b,a in zip(gg[valid],base[valid],cand[valid]):
   z=totals.setdefault(g,[0.,0.,0]); z[0]+=b; z[1]+=a; z[2]+=1
 return {g:((a/n)-(b/n))/((b/n)+.02**2) for g,(b,a,n) in totals.items()}

def choose(cache,A,T,K):
 S=[]
 for _ in range(K):
  options=[]
  for j in A:
   if j in S: continue
   losses=pooled_family_losses(cache,S+[j],T); options.append((np.mean(list(losses.values())) if losses else np.inf,int(j)))
  S.append(min(options)[1])
 return S

def main(which):
 X,names,groups,tasks=e.load(which); n=len(X); fold=e.folds(groups,5,'outer-'+which); sizes=np.bincount(fold,minlength=5); mintrain=n-max(sizes); P=len(tasks); K=4 if which=='mteb' else 2; rows=[]; panels=[]; start=__import__('time').time()
 for f in range(5):
  test=np.where(fold==f)[0]; pool=np.where(fold!=f)[0]; train=np.sort(e.rng(which,'blocked',f,'subsample').choice(pool,mintrain,replace=False)); xx=X[train]; gg=groups[train]; mod=e.fit(xx)
  for rot in range(2):
   perm=e.rng(which,'partition',rot).permutation(P); A=sorted(perm[:P//2]); T=sorted(perm[P//2:]); seed=(which,'blocked',f,rot)
   for mode in ['group','row']:
    inner=cache(xx,gg,seed,mode)
    S=choose(inner,A,T,K)
    for k in range(K+1):
     panel=S[:k]; pred=e.predict(X[test],mod,panel,T); returned=np.isfinite(X[np.ix_(test,panel)]).sum(1) if panel else np.zeros(len(test),int)
     panels.append((f,rot,mode,k,'|'.join(tasks[panel])))
     for a,i in enumerate(test):
      for j,t in enumerate(T):
       if np.isfinite(X[i,t]): rows.append((f,rot,mode,k,int(i),groups[i],int(t),float(X[i,t]),float(pred[a,j]),int(returned[a])))
  print(which,'matched',f,'elapsed',round(time.time()-start,1),flush=True)
 out=Path('outputs')/which; pd.DataFrame(rows,columns=['fold','rotation','mode','k','row','group','task','truth','prediction','returned']).to_parquet(out/'matched_cases.parquet',index=False); pd.DataFrame(panels,columns=['fold','rotation','mode','k','panel']).to_csv(out/'matched_panels.csv',index=False)
 d=pd.DataFrame(rows,columns=['fold','rotation','mode','k','row','group','task','truth','prediction','returned']); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['mode','k','group','row','rotation'],as_index=False).ae.mean().groupby(['mode','k','group','row'],as_index=False).ae.mean(); g=r.groupby(['mode','k','group'],as_index=False).ae.mean(); g.to_csv(out/'matched_families.csv',index=False)
 w=g[g.k==K].pivot(index='group',columns='mode',values='ae').dropna(); z=w['row']-w['group']; rgen=np.random.default_rng(20261204); idx=rgen.integers(len(z),size=(2000,len(z))); result={'groups':len(z),'row_minus_group':float(z.mean()),'ci':np.quantile(z.to_numpy()[idx].mean(axis=1),[.025,.975]).tolist()}; (out/'matched_primary.json').write_text(__import__('json').dumps(result,indent=2)+'\n'); print(which,result,flush=True)
if __name__=='__main__':main(sys.argv[1])
