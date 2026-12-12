"""Coordinate/reconstruction checks on four development cases per tree cell."""
import pickle,json,math
import numpy as np
from game import *
results={}
for dataset in ('german','acs'):
 with open('artifacts/'+dataset+'.pkl','rb') as f:s=pickle.load(f)
 bg=s['X'][s['background']]; d=bg.shape[1];dev=np.setdiff1d(s['fit'],s['background'])[:4]
 for key in ('rf','gb'):
  model=s['models'][key];arr=tree_arrays(model,key);errs=[];local=[];dummy=[]
  for n in dev:
   x=s['X'][n]
   if dataset=='acs':
    actual=tree_exact(arr,x,bg);ref,_=exhaustive(model,key,x,bg);errs.append(float(np.max(abs(actual-ref)))); dummy.append(0.)
   else:
    active=np.array([0,1,2,3,4,5,6,7]); fixed=np.tile(x,(len(bg),1));fixed[:,active]=bg[:,active]
    actual=tree_exact(arr,x,fixed)
    masks=np.array([sum(((j>>k)&1)<<int(f) for k,f in enumerate(active)) for j in range(1<<len(active))],dtype=np.uint32);v=masks_game(model,key,x,fixed,masks);ref=np.zeros(len(active))
    for k in range(len(active)):
     for m in range(1<<len(active)):
      if not m&(1<<k):ref[k]+=(v[m|(1<<k)]-v[m])/(len(active)*math.comb(len(active)-1,m.bit_count()))
    errs.append(float(np.max(abs(actual[active]-ref))));dummy.append(float(np.max(abs(np.delete(actual,active)))))
   actual=tree_exact(arr,x,bg);local.append(float(abs(actual.sum()-score(model,key,x[None])[0]+score(model,key,bg).mean())))
  results[dataset+'_'+key]={'dev_indices':dev.tolist(),'coord_abs_diff':errs,'excluded_abs':dummy,'local_accuracy_abs':local}
  assert max(errs+local+dummy)<1e-10
  print(dataset,key,'validated',flush=True)
with open('artifacts/oracle_validation.json','w') as f:json.dump(results,f,indent=2)
