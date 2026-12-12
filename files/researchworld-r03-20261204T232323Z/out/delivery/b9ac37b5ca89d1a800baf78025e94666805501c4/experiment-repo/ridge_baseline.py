"""Cold-row per-target ridge baseline on frozen pooled/tail panels, alpha group-CV tuned."""
import sys,time,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def ridge_fit(X,S,T,alpha):
 S=list(S); T=list(T); p=X[:,S]; finite=np.isfinite(p); n=finite.sum(0); mu=np.divide(np.nansum(p,0),n,out=np.full(len(S),.5),where=n>0); Z=np.c_[np.ones(len(X)),np.where(finite,p-mu,0),finite.astype(float)]; coefficients=np.zeros((Z.shape[1],len(T))); penalty=np.diag([0]+[alpha]*(Z.shape[1]-1))
 for j,t in enumerate(T):
  ok=np.isfinite(X[:,t]); z=Z[ok]; y=X[ok,t]
  if not len(y): coefficients[0,j]=.5
  else: coefficients[:,j]=np.linalg.lstsq(z.T@z+penalty,z.T@y,rcond=None)[0]
 return mu,coefficients

def ridge_predict(X,S,mod):
 mu,b=mod; p=X[:,S]; mask=np.isfinite(p); Z=np.c_[np.ones(len(X)),np.where(mask,p-mu,0),mask.astype(float)]; return np.clip(Z@b,0,1)

def main(which):
 X,names,groups,tasks=e.load(which); n=len(X); P=len(tasks); K=4 if which=='mteb' else 2; fold=e.folds(groups,5,'outer-'+which); m=n-max(np.bincount(fold,minlength=5)); out=Path('outputs')/which; panels=pd.read_csv(out/'panels.csv').fillna(''); records=[]; choices=[]; start=time.time()
 for f in range(5):
  pool=np.where(fold!=f)[0]; test=np.where(fold==f)[0]; train=np.sort(e.rng(which,'blocked',f,'subsample').choice(pool,m,replace=False)); xx=X[train]; gg=groups[train]; inner=e.folds(gg,5,('ridge',which,f))
  for rot in range(2):
   T=sorted(e.rng(which,'partition',rot).permutation(P)[P//2:])
   for method in ['pooled','tail']:
    panel=panels[(panels.scheme=='blocked')&(panels.fold==f)&(panels.rotation==rot)&(panels.k==K)&(panels.method==method)].iloc[0].panel; S=[int(np.where(tasks==x)[0][0]) for x in panel.split('|')]; vals=[]
    for alpha in [.01,.1,1.,10.]:
     losses=[]
     for h in range(5):
      tr=inner!=h; val=~tr; model=ridge_fit(xx[tr],S,T,alpha); pred=ridge_predict(xx[val],S,model); losses.extend(e.family_mse(xx[val],pred,T,gg[val]).values())
     vals.append((float(np.mean(losses)),alpha))
    alpha=min(vals)[1]; mod=ridge_fit(xx,S,T,alpha); pred=ridge_predict(X[test],S,mod); returned=np.isfinite(X[np.ix_(test,S)]).sum(1); choices.append((f,rot,method,alpha))
    for a,i in enumerate(test):
     for j,t in enumerate(T):
      if np.isfinite(X[i,t]): records.append((f,rot,method,int(i),groups[i],int(t),float(X[i,t]),float(pred[a,j]),int(returned[a])))
  print(which,'ridge',f,'elapsed',round(time.time()-start,1),flush=True)
 d=pd.DataFrame(records,columns=['fold','rotation','panel','row','group','task','truth','prediction','returned']); d.to_parquet(out/'ridge_cases.parquet',index=False); pd.DataFrame(choices,columns=['fold','rotation','panel','alpha']).to_csv(out/'ridge_choices.csv',index=False)
 d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['panel','group','row','rotation'],as_index=False).ae.mean().groupby(['panel','group','row'],as_index=False).ae.mean(); g=r.groupby(['panel','group'],as_index=False).ae.mean(); g.to_csv(out/'ridge_families.csv',index=False)
if __name__=='__main__':main(sys.argv[1])
