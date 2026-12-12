"""Run locked fixed-target and operational replays. See PROTOCOL.md."""
import os,sys,json,time,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd
from collections import defaultdict
from pathlib import Path
SEED=20261204

def stable(*x): return int.from_bytes(hashlib.sha256('|'.join(map(str,x)).encode()).digest()[:4],'little')
def rng(*x): return np.random.default_rng(stable(SEED,*x))

def load(which):
 if which=='mteb':
  d=pd.read_parquet('data/mteb_scores.parquet')
  sizes=d.groupby(['model','version']).size().reset_index(name='n').sort_values(['model','n','version'],ascending=[True,False,True]); chosen=sizes.drop_duplicates('model')[['model','version']]; d=d.merge(chosen,on=['model','version'])
  d['taskid']=d.task+'@'+d.revision; d=d.sort_values('path').drop_duplicates(['model','taskid']); counts=d.groupby('taskid').model.nunique().sort_values(ascending=False); tasks=sorted(counts.reset_index().sort_values(['model','taskid'],ascending=[False,True]).head(30).taskid)
  d=d[d.taskid.isin(tasks)]; m=d.pivot(index='model',columns='taskid',values='score').reindex(columns=tasks); names=m.index.to_numpy(); groups=np.array([s.split('__')[0] for s in names]); X=m.to_numpy()
 else:
  d=pd.read_parquet('data/oll.parquet'); d=d[(d['Weight type']=='Original') & d['Model sha'].notna()].drop_duplicates('Model sha').copy(); tasks=['IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO']; X=d[[s+' Raw' for s in tasks]].apply(pd.to_numeric,errors='coerce').to_numpy().copy(); X[(X<0)|(X>1)]=np.nan; names=d['Model sha'].astype(str).to_numpy(); base=d['Base Model'].fillna('').astype(str).to_numpy(); groups=np.array([b.lower().strip() if b.strip() else 'unknown' for b in base]); keep=np.isfinite(X).any(axis=1); X=X[keep]; names=names[keep]; groups=groups[keep]
 return X,np.asarray(names),groups,np.array(tasks)

def fit(X):
 mask=np.isfinite(X); n=mask.sum(0); mu=np.divide(np.nansum(X,0),n,out=np.full(X.shape[1],.5),where=n>0); z=np.where(mask,X-mu,0); N=mask.astype(float).T@mask.astype(float); C=np.divide(z.T@z,N,out=np.zeros_like(N),where=N>0); C*=N/(N+10)*.8; diag=np.divide((z*z).sum(0),n,out=np.full(len(n),.0004),where=n>0); np.fill_diagonal(C,np.maximum(diag,.0004)); eig,V=np.linalg.eigh(C); C=(V*np.maximum(eig,.0001))@V.T; return mu,C

def predict(X,model,S,T,clip=True):
 mu,C=model; T=np.array(T,dtype=int); out=np.broadcast_to(mu[T],(len(X),len(T))).copy()
 if S:
  S=np.array(S,dtype=int); masks=np.isfinite(X[:,S]); unique,inv=np.unique(masks,axis=0,return_inverse=True)
  for i,mask in enumerate(unique):
   if not mask.any(): continue
   rows=np.where(inv==i)[0]; o=S[mask]; coeff=np.linalg.solve(C[np.ix_(o,o)],C[np.ix_(o,T)]); out[rows]+=(X[np.ix_(rows,o)]-mu[o])@coeff
 return np.clip(out,0,1) if clip else out

def folds(groups,nfold,seed):
 u,inv,c=np.unique(groups,return_inverse=True,return_counts=True); order=np.lexsort((rng(seed).random(len(u)),-c)); size=np.zeros(nfold,int); mapping=np.zeros(len(u),int)
 for i in order:
  f=np.argmin(size); mapping[i]=f; size[f]+=c[i]
 return mapping[inv]

def cvar(x):
 x=np.sort(np.asarray(x))[::-1]; mass=len(x)*.25; n=int(mass); return (x[:n].sum()+(mass-n)*x[n] if n<len(x) else x.sum())/mass

def family_mse(X,pred,T,groups):
 y=X[:,T]; valid=np.isfinite(y); sq=np.where(valid,(y-pred)**2,0); n=valid.sum(1); row=np.divide(sq.sum(1),n,out=np.full(len(n),np.nan),where=n>0); good=np.isfinite(row); u,inv=np.unique(groups[good],return_inverse=True); sums=np.bincount(inv,weights=row[good]); counts=np.bincount(inv); return dict(zip(u,sums/counts))

def inner_cache(X,groups,seed):
 n=min(5,len(np.unique(groups))); f=folds(groups,n,seed); cache=[]
 for i in range(n):
  tr=f!=i; va=~tr
  if tr.sum() and va.sum(): cache.append((X[va],groups[va],fit(X[tr])))
 return cache

def select(X,groups,A,T,k,method,seed,operational=False):
 model=fit(X); S=[]; cache=inner_cache(X,groups,seed) if method in ('mean','tail') else None
 for step in range(k):
  vals=[]
  for j in A:
   if j in S: continue
   new=S+[j]; target=[t for t in (A if operational else T) if t not in new]
   if not target: continue
   if method=='pooled':
    _,C=model; c=C[np.ix_(new,target)]; val=-np.trace(c.T@np.linalg.solve(C[np.ix_(new,new)],c))/len(target)
   else:
    ds=[]
    for xx,gg,mod in cache:
     base=family_mse(xx,predict(xx,mod,[],target),target,gg); alt=family_mse(xx,predict(xx,mod,new,target),target,gg)
     ds.extend((alt[g]-v)/(v+.02**2) for g,v in base.items() if g in alt)
    val=np.mean(ds) if ds else float('inf')
    if method=='tail' and ds: val=.5*val+.5*cvar(ds)
   vals.append((val,int(j)))
  if not vals: break
  S.append(min(vals)[1])
 return S

def run(which):
 X,names,groups,tasks=load(which); N,P=X.shape; print(which,N,P,len(np.unique(groups)),flush=True)
 out=Path('outputs')/which; out.mkdir(parents=True,exist_ok=True)
 pd.DataFrame({'row':np.arange(N),'name':names,'group':groups,'observed':np.isfinite(X).sum(1)}).to_csv(out/'rows.csv',index=False)
 pd.DataFrame({'task':tasks,'observed':np.isfinite(X).sum(0)}).to_csv(out/'tasks.csv',index=False)
 pd.DataFrame(X,index=names,columns=tasks).to_parquet(out/'matrix.parquet')
 blocked=folds(groups,5,'outer-'+which); perm=rng(which,'rows').permutation(N); rowfold=np.empty(N,int); sizes=np.bincount(blocked,minlength=5); start=0
 for f,n in enumerate(sizes): rowfold[perm[start:start+n]]=f; start+=n
 mintrain=min(N-sizes); rotations=2; maxk=4 if which=='mteb' else 2; opk=8 if which=='mteb' else 3
 # Output per-cell records; panel identity and query-return counts allow independent auditing.
 records=[]; panels=[]; starttime=time.time()
 for scheme,foldid in [('blocked',blocked),('row',rowfold)]:
  for f in range(5):
   test=np.where(foldid==f)[0]; pool=np.where(foldid!=f)[0]; train=np.sort(rng(which,scheme,f,'subsample').choice(pool,mintrain,replace=False)); xx=X[train]; gg=groups[train]; mod=fit(xx)
   for rotation in range(rotations+1):
    op=rotation==rotations
    pp=rng(which,'partition',rotation).permutation(P); A=sorted(pp[:P//2]) if not op else list(range(P)); T=sorted(pp[P//2:]) if not op else list(range(P)); K=opk if op else maxk
    paths={}
    for method in ['pooled','mean','tail']:
     paths[method]=select(xx,gg,A,T,K,method,(which,scheme,f,rotation),op)
    for rep in range(10): paths[f'random{rep}']=list(rng(which,'random',rotation,rep).permutation(A)[:K])
    for method,path in paths.items():
     for k in range(K+1):
      S=path[:k]; target=[t for t in T if not(op and t in S)]; pred=predict(X[test],mod,S,target); returned=np.isfinite(X[np.ix_(test,S)]).sum(1) if S else np.zeros(len(test),int); sib=np.array([sum(groups[train]==groups[i]) for i in test])
      panels.append(dict(scheme=scheme,fold=f,rotation=rotation,operational=op,method=method,k=k,panel='|'.join(tasks[S]),ntrain=len(train)))
      for a,i in enumerate(test):
       for b,j in enumerate(target):
        if np.isfinite(X[i,j]): records.append((scheme,f,rotation,op,method,k,int(i),str(groups[i]),int(j),float(X[i,j]),float(pred[a,b]),int(returned[a]),int(sib[a])))
    print(which,scheme,f,rotation,'elapsed',round(time.time()-starttime,1),flush=True)
  pd.DataFrame(records,columns=['scheme','fold','rotation','operational','method','k','row','group','task','truth','prediction','returned','siblings']).to_parquet(out/f'cases_{scheme}.parquet',index=False); records=[]
 pd.DataFrame(panels).to_csv(out/'panels.csv',index=False)
if __name__=='__main__': run(sys.argv[1])
