"""Pre-test real model reconstruction, comparator fidelity and cap timings."""
import json,pickle,time
import numpy as np
import shap  # exclude one-time library import from every per-request timing
from game import *
from comparators import *
from policies import scores
out={}
for dataset in ('german','acs'):
 with open('artifacts/'+dataset+'.pkl','rb') as f:s=pickle.load(f)
 bg=s['X'][s['background']];d=bg.shape[1];x=s['X'][np.setdiff1d(s['fit'],s['background'])[0]]
 for key,model in s['models'].items():
  e={'timing':{},'kernel_rows':{},'reconstruction_max_abs':None}
  masks=np.random.default_rng(123).integers(0,2**d,20); masks=np.r_[0,2**d-1,masks];bits=((masks[:,None]>>np.arange(d))&1).astype(bool);hybrids=np.where(bits[:,None,:],x,bg[None,:,:]).reshape(-1,d)
  if key=='rf': rec=np.mean([tree.predict_proba(hybrids)[:,1] for tree in model.estimators_],axis=0)
  elif key=='gb':rec=model._raw_predict_init(hybrids).ravel()+model.learning_rate*sum(tree.predict(hybrids) for tree in model.estimators_[:,0])
  else: rec=score(model,key,hybrids)
  e['reconstruction_max_abs']=float(np.max(abs(rec-score(model,key,hybrids))))
  for P in (2,8,24):
   Q=2+2*(d-1)*P
   for method in ('permutation','kernel','leverage','wls'):
    t=[];u=[];errors=[]
    for j in range(4):
     start=time.perf_counter()
     if method=='permutation': a,n=permutation(model,key,x,bg,P,np.random.default_rng(j)); scores(a);v=a.mean(axis=0);u.append(n)
     elif method=='kernel':v,rows,setup=kernel(model,key,x,bg,Q,j);u.append(rows)
     else:v,n,rows=regression(model,key,x,bg,Q,np.random.default_rng(j),method);u.append(n)
     t.append(time.perf_counter()-start);errors.append(abs(v.sum()-(score(model,key,x[None])[0]-score(model,key,bg).mean())))
    e['timing'][method+'_'+str(P)]=t;e['kernel_rows'][method+'_'+str(P)]=u;e[method+'_'+str(P)+'_efficiency_max']=float(max(errors))
  out[dataset+'_'+key]=e;print(dataset,key,e['reconstruction_max_abs'],flush=True)
# Verify all quotas, complement closure, uniqueness, weight finiteness.
fixture={}
for d in (10,20):
 for P in (2,8,24):
  q=2+2*(d-1)*P;sampler=CoalitionSampler(d,np.ones(d-1),random_state=42);sampler.sample(q);z=sampler._sampled_coalitions_matrix
  s={tuple(r) for r in z};assert len(s)==q and all(tuple(~r) in s for r in z)
  sz=z.sum(axis=1);prob=sampler._sampled_coalitions_probability
  assert sum(sz==0)==sum(sz==d)==1 and np.all(prob>0)
  fixture[f'd{d}_P{P}']={'Q':q,'unique':len(s),'pairs':(q-2)//2,'quota':np.bincount(sz,minlength=d+1).tolist(),'probabilities':prob[:10].tolist()}
with open('artifacts/pilot_extra.json','w') as f:json.dump({'cells':out,'leverage_fixture':fixture},f,indent=2)
