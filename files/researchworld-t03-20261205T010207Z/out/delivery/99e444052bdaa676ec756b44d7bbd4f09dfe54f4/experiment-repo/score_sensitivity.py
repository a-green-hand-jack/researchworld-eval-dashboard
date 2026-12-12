"""ACS GB probability-scale same-fit, same-masks comparison on prelocked 128 ID hashes."""
import os,pickle,hashlib,math
import numpy as np
from game import *
with open('artifacts/acs.pkl','rb') as f:s=pickle.load(f)
model=s['models']['gb'];bg=s['X'][s['background']];d=bg.shape[1]
selected=sorted(range(len(s['test'])),key=lambda n:hashlib.sha256(f'acs-score-sensitivity-v1:{n}'.encode()).digest())[:128]
os.makedirs('artifacts/score_sensitivity',exist_ok=True)
for n in selected:
 path=f'artifacts/score_sensitivity/{n:04}.npz'
 if os.path.exists(path):continue
 x=s['X'][s['test'][n]];exact,vals=exhaustive(model,'gb',x,bg,probability=True);out=np.zeros((16,8,d))
 for r in range(16):
  rng=np.random.default_rng(np.random.SeedSequence([140921,1,1,1,n,8,r]));paths=pair_masks(d,8,rng)
  for j,pair in enumerate(paths):
   for order,pth in pair:out[r,j,order]+=np.diff(vals[pth])*.5
 np.savez_compressed(path,exact=exact,pairs=out,index=s['test'][n])
 print(n,flush=True)
