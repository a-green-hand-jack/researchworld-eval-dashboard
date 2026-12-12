"""Run comparators with original library KernelSHAP and pinned leverage sampler.
Usage: python run_comparators.py DATASET MODEL SPLIT START STOP
"""
import os,sys,pickle,time,warnings
import numpy as np
from comparators import kernel,regression
warnings.filterwarnings('ignore',category=UserWarning)
name,key,split,start,stop=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5])
with open('artifacts/'+name+'.pkl','rb') as f:s=pickle.load(f)
model=s['models'][key];bg=s['X'][s['background']];d=bg.shape[1]
os.makedirs(f'artifacts/comparators/{name}_{key}_{split}',exist_ok=True)
for n in range(start,min(stop,len(s[split]))):
 path=f'artifacts/comparators/{name}_{key}_{split}/{n:04}.npz'
 if os.path.exists(path):continue
 x=s['X'][s[split][n]]; result={}
 for P in (2,8,24):
  Q=2+2*(d-1)*P
  for method in ('kernel','leverage','wls'):
   phis=np.full((16,d),np.nan); seconds=np.full(16,np.nan);rows=np.full(16,-1);unique=np.full(16,-1);errors=[]
   for r in range(16):
    rng=np.random.default_rng(np.random.SeedSequence([251215,0 if name=='german' else 1,{'rf':0,'gb':1,'mlp':2}[key],0 if split=='cal' else 1,n,P,r,{'kernel':1,'leverage':2,'wls':3}[method]]));startt=time.perf_counter()
    try:
     if method=='kernel':
      phi,nrows,setup=kernel(model,key,x,bg,Q,int(rng.integers(2**32))); rows[r]=nrows;unique[r]=-1
     else: phi,nmask,nrows=regression(model,key,x,bg,Q,rng,method);rows[r]=nrows;unique[r]=nmask
     phis[r]=phi
    except Exception as e:errors.append(f'{r}:{type(e).__name__}:{e}')
    seconds[r]=time.perf_counter()-startt
   for suffix,val in [('phi',phis),('seconds',seconds),('rows',rows),('unique',unique),('errors',np.asarray(errors,dtype='U300'))]:result[f'{method}_{P}_{suffix}']=val
 np.savez_compressed(path,**result)
 if n%10==0:print(name,key,split,n,flush=True)
