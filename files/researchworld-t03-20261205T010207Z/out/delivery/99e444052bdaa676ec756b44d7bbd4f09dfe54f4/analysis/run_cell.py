"""Compute full per-case pairs and exact reference, using cached coalition values.
Usage: python run_cell.py DATASET MODEL SPLIT START STOP
This is offline throughput mode, NOT a latency benchmark.
"""
import os,sys,pickle,time,math
import numpy as np
from game import *
name,key,split,start,stop=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5])
with open('artifacts/'+name+'.pkl','rb') as f:s=pickle.load(f)
model=s['models'][key];bg=s['X'][s['background']];d=bg.shape[1];arrays=tree_arrays(model,key) if key!='mlp' else None
os.makedirs(f'artifacts/cases/{name}_{key}_{split}',exist_ok=True)
caps=[2,8,24]; repeats=16
for n in range(start,min(stop,len(s[split]))):
    path=f'artifacts/cases/{name}_{key}_{split}/{n:04}.npz'
    if os.path.exists(path):continue
    t=time.perf_counter();idx=s[split][n];x=s['X'][idx]
    paths={}; masks={0,(1<<d)-1}
    for P in caps:
        for r in range(repeats):
            rng=np.random.default_rng(np.random.SeedSequence([140921,0 if name=='german' else 1,{'rf':0,'gb':1,'mlp':2}[key],0 if split=='cal' else 1,n,P,r]))
            pp=pair_masks(d,P,rng);paths[P,r]=pp
            masks.update(m for pair in pp for _,pth in pair for m in pth)
    if name=='acs': masks=set(range(1<<d))
    masks=np.array(sorted(masks),dtype=np.uint32)
    vv=np.concatenate([masks_game(model,key,x,bg,masks[i:i+128]) for i in range(0,len(masks),128)])
    val=dict(zip(masks.tolist(),vv.tolist()))
    if arrays is not None: exact=tree_exact(arrays,x,bg)
    else:
        exact=np.zeros(d)
        for j in range(d):
            for mask in range(1<<d):
                if not mask&(1<<j):exact[j]+=(val[mask|(1<<j)]-val[mask])/(d*math.comb(d-1,mask.bit_count()))
    packed={}
    for P in caps:
        out=np.zeros((repeats,P,d))
        for r in range(repeats):
            for j,pair in enumerate(paths[P,r]):
                for order,pth in pair:
                    out[r,j,order]+=np.diff([val[m] for m in pth])*.5
        packed[f'pairs_{P}']=out
    baseline=val[0]; full=val[(1<<d)-1]
    np.savez_compressed(path,exact=exact,baseline=baseline,full=full,index=idx,unique_masks=len(masks),seconds=time.perf_counter()-t,**packed)
    if n%25==0:print(name,key,split,n,'sec',round(time.perf_counter()-t,2),flush=True)
