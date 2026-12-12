"""Proxy sibling subgroup and training support of fixed-target panels."""
import sys,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def main(which):
 X,names,groups,tasks=e.load(which); n=len(X); b=e.folds(groups,5,'outer-'+which); sizes=np.bincount(b,minlength=5); minimum=n-max(sizes); order=e.rng(which,'rows').permutation(n); rf=np.empty(n,int); st=0
 for f,size in enumerate(sizes): rf[order[st:st+size]]=f; st+=size
 out=Path('outputs')/which; K=4 if which=='mteb' else 2; row=pd.read_parquet(out/'cases_row.parquet'); block=pd.read_parquet(out/'cases_blocked.parquet'); both=pd.concat([row,block]); d=both[(~both.operational)&(both.k==K)&(both.method.str.startswith(('pooled','random')))].copy(); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['scheme','method','group','row','rotation','siblings'],as_index=False).ae.mean(); r['method']=r.method.str.replace(r'^random\d+$','random',regex=True); r=r.groupby(['scheme','method','group','row','siblings'],as_index=False).ae.mean(); sib=set(r[(r.scheme=='row')&(r.siblings>0)].row); r=r[r.row.isin(sib)]; g=r.groupby(['scheme','method','group'],as_index=False).ae.mean(); w=g.pivot(index='group',columns=['scheme','method'],values='ae').dropna(); z=(w['row','random']-w['row','pooled'])-(w['blocked','random']-w['blocked','pooled']); rg=np.random.default_rng(20261204); idx=rg.integers(len(z),size=(2000,len(z))); ans={'proxy_sibling_rows':len(sib),'proxy_sibling_groups':len(z),'interaction':float(z.mean()),'ci':np.quantile(z.to_numpy()[idx].mean(axis=1),[.025,.975]).tolist()}; (out/'sibling_primary.json').write_text(__import__('json').dumps(ans,indent=2)+'\n'); print(which,ans)
 panels=pd.read_csv(out/'panels.csv').fillna(''); rec=[]
 for scheme,foldid in [('blocked',b),('row',rf)]:
  for f in range(5):
   pool=np.where(foldid!=f)[0]; train=np.sort(e.rng(which,scheme,f,'subsample').choice(pool,minimum,replace=False)); mask=np.isfinite(X[train]); pair=mask.astype(int).T@mask.astype(int)
   for rot in range(2):
    T=sorted(e.rng(which,'partition',rot).permutation(len(tasks))[len(tasks)//2:]); selected=panels[(panels.scheme==scheme)&(panels.fold==f)&(panels.rotation==rot)&(panels.k==K)&(panels.method=='pooled')].iloc[0].panel.split('|'); S=[int(np.where(tasks==x)[0][0]) for x in selected]
    for s in S:
     for t in T: rec.append((scheme,f,rot,tasks[s],tasks[t],int(pair[s,t])))
 pd.DataFrame(rec,columns=['scheme','fold','rotation','probe','target','pair_count']).to_csv(out/'support.csv',index=False)
if __name__=='__main__':main(sys.argv[1])
