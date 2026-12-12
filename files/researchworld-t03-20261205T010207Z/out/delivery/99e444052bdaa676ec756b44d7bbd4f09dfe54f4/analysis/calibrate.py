"""Freeze policy thresholds from seed 4 only, before any test jobs."""
import glob,json,os
import numpy as np
from policies import scores

def threshold(a,target):
    a=np.asarray(a); n=len(a);desired=target*n
    if desired<=0:return {'threshold':None,'tie_probability':0.,'constant':False}
    if desired>=n:return {'threshold':None,'tie_probability':1.,'constant':True}
    desc=np.sort(a)[::-1];t=float(desc[int(np.ceil(desired))-1]);gt=int((a>t).sum());eq=int((a==t).sum())
    return {'threshold':t,'tie_probability':float((desired-gt)/eq),'constant':None}

out={'seed':4,'tie_key_seed':961145,'cells':{}}
for name in ('german','acs'):
 for model in (('rf','gb') if name=='german' else ('rf','gb','mlp')):
  n=150 if name=='german' else 250; files=sorted(glob.glob(f'artifacts/cases/{name}_{model}_cal/*.npz'))
  if len(files)!=n:raise RuntimeError(f'incomplete calibration {name}_{model} {len(files)}/{n}')
  results={}
  for P in (2,8,24):
   s=[scores(np.load(path)[f'pairs_{P}'][4]) for path in files];target=float(np.mean([x['split'] for x in s])); entry={'split_rate':target,'N':n,'scores':{}}
   for field in ('margin','maxse','contrast'):
    a=[x[field] for x in s];entry['scores'][field]={'matched':threshold(a,target),'coverage65':threshold(a,.65)}
   results[str(P)]=entry
  out['cells'][name+'_'+model]=results
os.makedirs('lock',exist_ok=True)
with open('lock/calibration.json','w') as f:json.dump(out,f,indent=2)
