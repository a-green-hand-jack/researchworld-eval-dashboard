"""Same-row, same-target all-returned MTEB probe-removal stress test."""
import json,numpy as np,pandas as pd
from pathlib import Path
import experiment as e

def main():
 X,names,groups,tasks=e.load('mteb'); n=len(X); P=len(tasks); folds=e.folds(groups,5,'outer-mteb'); m=n-max(np.bincount(folds,minlength=5)); out=Path('outputs/mteb'); panels=pd.read_csv(out/'panels.csv').fillna(''); records=[]
 for f in range(5):
  pool=np.where(folds!=f)[0]; test=np.where(folds==f)[0]; train=np.sort(e.rng('mteb','blocked',f,'subsample').choice(pool,m,replace=False)); mod=e.fit(X[train])
  for rot in range(2):
   p=panels[(panels.scheme=='blocked')&(panels.fold==f)&(panels.rotation==rot)&(panels.method=='pooled')&(panels.k==4)].iloc[0].panel; S=[int(np.where(tasks==x)[0][0]) for x in p.split('|')]; testfull=test[np.isfinite(X[np.ix_(test,S)]).all(1)]; T=sorted(e.rng('mteb','partition',rot).permutation(P)[P//2:]); rand=sorted(e.rng('probe-ablation',f,rot).choice(4,2,replace=False)); variants={'full':S,'drop_first_two':S[2:],'random_two':list(np.array(S)[rand])}
   for cond,sub in variants.items():
    pred=e.predict(X[testfull],mod,sub,T)
    for a,i in enumerate(testfull):
     for j,t in enumerate(T):
      if np.isfinite(X[i,t]): records.append((f,rot,cond,int(i),groups[i],int(t),float(X[i,t]),float(pred[a,j]),'|'.join(tasks[sub])))
 d=pd.DataFrame(records,columns=['fold','rotation','condition','row','group','task','truth','prediction','returned_panel']); d.to_parquet(out/'probe_ablation_cases.parquet',index=False); d['ae']=(d.truth-d.prediction).abs(); r=d.groupby(['condition','group','row','rotation'],as_index=False).ae.mean().groupby(['condition','group','row'],as_index=False).ae.mean(); g=r.groupby(['condition','group'],as_index=False).ae.mean(); g.to_csv(out/'probe_ablation_groups.csv',index=False); w=g.pivot(index='group',columns='condition',values='ae').dropna(); gen=np.random.default_rng(20261204); ix=gen.integers(len(w),size=(2000,len(w))); ans={'rows':int(d.row.nunique()),'groups':len(w),'target_cells_per_condition':int(len(d)/3),'family_macro_mae':w.mean().to_dict()}
 for condition in ['random_two','drop_first_two']:
  delta=(w[condition]-w['full']).to_numpy(); ans[condition+'_minus_full']={'mean':float(delta.mean()),'ci':np.quantile(delta[ix].mean(axis=1),[.025,.975]).tolist()}
 (out/'probe_ablation.json').write_text(json.dumps(ans,indent=2)+'\n'); print(ans)
if __name__=='__main__': main()
