"""Post-hoc metadata-only single-evaluator-version sensitivity; same roster and fold sizes."""
import numpy as np,pandas as pd,json
from pathlib import Path
import experiment as e

def main():
 X,names,groups,tasks=e.load('mteb'); src=pd.read_parquet('data/mteb_scores.parquet'); sz=src.groupby(['model','version']).size().reset_index(name='n').sort_values(['model','n','version'],ascending=[True,False,True]); src=src.merge(sz.drop_duplicates('model')[['model','version']],on=['model','version']); src['taskid']=src.task+'@'+src.revision; src=src[src.taskid.isin(tasks)].sort_values('path').drop_duplicates(['model','taskid']); v=src[src.mteb_version=='1.18.0']; mask=v.pivot(index='model',columns='taskid',values='mteb_version').reindex(index=names,columns=tasks).notna().to_numpy(); X=np.where(mask,X,np.nan); N=len(X); b=e.folds(groups,5,'outer-mteb'); sizes=np.bincount(b,minlength=5); mintrain=N-max(sizes); perm=e.rng('mteb','rows').permutation(N); rf=np.empty(N,int); st=0
 for f,s in enumerate(sizes): rf[perm[st:st+s]]=f; st+=s
 rows=[]; panels=[]; P=len(tasks)
 for scheme,fold in [('blocked',b),('row',rf)]:
  for f in range(5):
   test=np.where(fold==f)[0]; pool=np.where(fold!=f)[0]; train=np.sort(e.rng('mteb',scheme,f,'subsample').choice(pool,mintrain,replace=False)); model=e.fit(X[train]);
   for rot in range(2):
    perm=e.rng('mteb','partition',rot).permutation(P); A=sorted(perm[:P//2]); T=sorted(perm[P//2:]); pooled=e.select(X[train],groups[train],A,T,4,'pooled',('version',scheme,f,rot)); paths={'pooled':pooled}; paths.update({f'random{rep}':list(e.rng('mteb','random',rot,rep).permutation(A)[:4]) for rep in range(10)})
    for method,S in paths.items():
     pred=e.predict(X[test],model,S,T); panels.append((scheme,f,rot,method,'|'.join(tasks[S])))
     for a,i in enumerate(test):
      for j,t in enumerate(T):
       if np.isfinite(X[i,t]): rows.append((scheme,f,rot,method,int(i),groups[i],int(t),float(X[i,t]),float(pred[a,j])))
 d=pd.DataFrame(rows,columns=['scheme','fold','rotation','method','row','group','task','truth','prediction']); out=Path('outputs/mteb'); d.to_parquet(out/'version_cases.parquet',index=False); pd.DataFrame(panels,columns=['scheme','fold','rotation','method','panel']).to_csv(out/'version_panels.csv',index=False); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['scheme','method','rotation','group','row'],as_index=False).ae.mean(); r['method']=r.method.str.replace(r'^random\d+$','random',regex=True); r=r.groupby(['scheme','method','group','row'],as_index=False).ae.mean(); g=r.groupby(['scheme','method','group'],as_index=False).ae.mean(); w=g.pivot(index='group',columns=['scheme','method'],values='ae').dropna(); z=w['row','random']-w['row','pooled']-w['blocked','random']+w['blocked','pooled']; gen=np.random.default_rng(20261204); ix=gen.integers(len(z),size=(2000,len(z))); a={'version':'1.18.0','retained_cells':int(mask.sum()),'retained_rows':int(mask.any(1).sum()),'paired_groups':len(z),'interaction':float(z.mean()),'ci':np.quantile(z.to_numpy()[ix].mean(1),[.025,.975]).tolist()}; (out/'version_primary.json').write_text(json.dumps(a,indent=2)+'\n'); print(a)
if __name__=='__main__': main()
