"""Simultaneous one-sided bootstrap upper band over tested operational k, conditional on fitted folds."""
import sys,json,numpy as np,pandas as pd
from pathlib import Path

def main(which):
 out=Path('outputs')/which; d=pd.read_csv(out/'family_metrics.csv'); d=d[(d.scheme=='blocked')&(d.operational)&(d.method=='tail')]; w=d.pivot(index='group',columns='k',values='mae'); A=w.to_numpy(); observed=np.isfinite(A); values=np.where(observed,A,0); point=values.sum(0)/observed.sum(0); gen=np.random.default_rng(20261204); B=5000; sums=np.empty((B,A.shape[1])); count=np.empty_like(sums)
 # multinomial family bootstrap retains all budgets in the same resample
 for i in range(B):
  idx=gen.integers(len(A),size=len(A)); count[i]=observed[idx].sum(0); sums[i]=values[idx].sum(0)
 boot=np.divide(sums,count,out=np.full_like(sums,np.nan),where=count>0); critical=np.quantile(np.nanmax(point[None,:]-boot,axis=1),.95); upper=point+critical
 r=pd.DataFrame({'k':w.columns,'mae':point,'simultaneous_upper_95':upper,'families':observed.sum(0)}); r.to_csv(out/'budget_band.csv',index=False)
 ans={'method':'tail','scheme':'blocked','bootstrap_replicates':B,'max_centered_one_sided_correction':float(critical),'crossings':{str(t):next((int(k) for k,u in zip(w.columns,upper) if u<=t),None) for t in [.02,.05]},'interpretation':'conditional on shared fitted folds; changing families and unqueried target composition, observed outcomes only'}; (out/'budget_band.json').write_text(json.dumps(ans,indent=2)+'\n'); print(which,ans)
if __name__=='__main__':main(sys.argv[1])
