"""Uncached same-thread latency on ID-hash-selected test subset; not service SLA."""
import hashlib,os,pickle,time
import numpy as np,pandas as pd,shap
from game import *
from policies import scores
from comparators import kernel,regression
rows=[]
for name in ('german','acs'):
 with open('artifacts/'+name+'.pkl','rb') as f:s=pickle.load(f)
 bg=s['X'][s['background']];d=bg.shape[1]
 chosen=sorted(range(len(s['test'])),key=lambda n:hashlib.sha256(f'latency-v1:{name}:{n}'.encode()).digest())[:32]
 for key,model in s['models'].items():
  arr=tree_arrays(model,key) if key!='mlp' else None
  if arr is not None:tree_exact(arr,s['X'][s['fit'][0]],bg) # compile only, not attribution cache
  for n in chosen:
   x=s['X'][s['test'][n]]
   for P in (2,8,24):
    Q=2+2*(d-1)*P
    for method in ('permutation','kernel','leverage','wls','two_full_permutation'):
     rng=np.random.default_rng(np.random.SeedSequence([120733,0 if name=='german' else 1,{'rf':0,'gb':1,'mlp':2}[key],n,P,{'permutation':0,'kernel':1,'leverage':2,'wls':3,'two_full_permutation':4}[method]]));t=time.perf_counter();unique=-1;setup=0;setup_seconds=0.
     try:
      if method in ('permutation','two_full_permutation'):
       a,unique=permutation(model,key,x,bg,P,rng);scores(a);numrows=unique*len(bg)
       if method=='two_full_permutation':b,u2=permutation(model,key,x,bg,P,rng);numrows+=u2*len(bg);unique+=u2
      elif method=='kernel':_,numrows,setup,setup_seconds=kernel(model,key,x,bg,Q,int(rng.integers(2**32)),timing=True)
      else:_,unique,numrows=regression(model,key,x,bg,Q,rng,method)
      error=''
     except Exception as e:numrows=-1;error=repr(e)
     rows.append({'dataset':name,'model':key,'case':n,'cap':P,'method':method,'booked_masks':Q*(2 if method=='two_full_permutation' else 1),'unique_masks':unique,'predictor_rows':numrows,'setup_rows':setup,'setup_seconds':setup_seconds,'seconds':time.perf_counter()-t,'error':error})
   t=time.perf_counter()
   if arr is None:exact,_=exhaustive(model,key,x,bg)
   else:exact=tree_exact(arr,x,bg)
   rows.append({'dataset':name,'model':key,'case':n,'cap':0,'method':'exact_access','booked_masks':np.nan,'unique_masks':np.nan,'predictor_rows':np.nan,'setup_rows':0,'seconds':time.perf_counter()-t,'error':''})
  print(name,key,flush=True)
os.makedirs('artifacts/exports',exist_ok=True);pd.DataFrame(rows).to_csv('artifacts/exports/latency.csv.gz',index=False,compression='gzip')
