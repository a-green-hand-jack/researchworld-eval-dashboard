"""Score-blind independently mapped linked-subset split sensitivity; not the primary cohort."""
import sys,json,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def main(which):
 X,names,_,tasks=e.load(which); mapping=pd.read_csv(f'inputs/{which}-mapping.csv').set_index('row_key').reindex(names); keep=mapping.linked_group.notna().to_numpy(); original=np.where(keep)[0]; X=X[keep]; names=names[keep]; groups=mapping.linked_group.to_numpy()[keep]; N=len(X); P=len(tasks); K=4 if which=='mteb' else 2
 b=e.folds(groups,5,which+'-linked'); sizes=np.bincount(b,minlength=5); order=e.rng(which,'linked','rows').permutation(N); rf=np.empty(N,int); st=0
 for f,s in enumerate(sizes): rf[order[st:st+s]]=f; st+=s
 mintrain=N-max(sizes); rows=[]; panels=[]
 for scheme,fold in [('blocked',b),('row',rf)]:
  for f in range(5):
   test=np.where(fold==f)[0]; pool=np.where(fold!=f)[0]; train=np.sort(e.rng(which,'linked',scheme,f,'subsample').choice(pool,mintrain,replace=False)); mod=e.fit(X[train]); sib=np.array([sum(groups[train]==groups[i]) for i in test]);
   for rot in range(2):
    perm=e.rng(which,'partition',rot).permutation(P); A=sorted(perm[:P//2]); T=sorted(perm[P//2:]); pooled=e.select(X[train],groups[train],A,T,K,'pooled',('linked',which,scheme,f,rot)); paths={'pooled':pooled}; paths.update({f'random{rep}':list(e.rng(which,'random',rot,rep).permutation(A)[:K]) for rep in range(10)})
    for method,S in paths.items():
     pred=e.predict(X[test],mod,S,T); panels.append((scheme,f,rot,method,'|'.join(tasks[S]),len(train)))
     for a,i in enumerate(test):
      for j,t in enumerate(T):
       if np.isfinite(X[i,t]): rows.append((scheme,f,rot,method,int(original[i]),str(groups[i]),int(t),float(X[i,t]),float(pred[a,j]),int(sib[a])))
 d=pd.DataFrame(rows,columns=['scheme','fold','rotation','method','row','group','task','truth','prediction','siblings']); out=Path('outputs')/which; d.to_parquet(out/'linked_cases.parquet',index=False); pd.DataFrame(panels,columns=['scheme','fold','rotation','method','panel','train_count']).to_csv(out/'linked_panels.csv',index=False); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['scheme','method','rotation','group','row','siblings'],as_index=False).ae.mean(); r['method']=r.method.str.replace(r'^random\d+$','random',regex=True); r=r.groupby(['scheme','method','group','row','siblings'],as_index=False).ae.mean(); sibrows=set(r[(r.scheme=='row')&(r.siblings>0)].row)
 def contrast(r):
  g=r.groupby(['scheme','method','group'],as_index=False).ae.mean(); w=g.pivot(index='group',columns=['scheme','method'],values='ae').dropna(); z=w['row','random']-w['row','pooled']-w['blocked','random']+w['blocked','pooled']; gen=np.random.default_rng(20261204); ix=gen.integers(len(z),size=(2000,len(z))); return {'groups':len(z),'interaction':float(z.mean()),'ci':np.quantile(z.to_numpy()[ix].mean(1),[.025,.975]).tolist()}
 a={'rows':N,'groups':len(np.unique(groups)),'max_group':int(pd.Series(groups).value_counts().max()),'fold_sizes':sizes.tolist(),'training_count':int(mintrain),'sibling_available_rows':len(sibrows),'all':contrast(r),'sibling_available':contrast(r[r.row.isin(sibrows)])}; (out/'linked_primary.json').write_text(json.dumps(a,indent=2)+'\n'); print(which,a)
if __name__=='__main__':main(sys.argv[1])
