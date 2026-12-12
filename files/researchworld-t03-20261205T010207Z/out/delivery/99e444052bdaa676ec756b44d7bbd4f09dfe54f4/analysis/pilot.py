"""Development-only validation and latency pilot; never reads held-out features."""
import json,pickle,time,platform,sys
import numpy as np, shap, sklearn, scipy
from game import *
from policies import scores

report={'versions':{'python':platform.python_version(),'numpy':np.__version__,'sklearn':sklearn.__version__,'scipy':scipy.__version__,'shap':shap.__version__},'cells':{}}
for dataset in ('german','acs'):
    with open('artifacts/'+dataset+'.pkl','rb') as f:s=pickle.load(f)
    bg=s['X'][s['background']]; d=bg.shape[1]
    # Development only, disjoint from background.
    dev=np.setdiff1d(s['fit'],s['background'])[:4]
    for key,model in s['models'].items():
        x=s['X'][dev[0]]; arr=tree_arrays(model,key) if key!='mlp' else None
        entry={}; t=time.perf_counter()
        if arr is not None:
            exact=tree_exact(arr,x,bg); entry['tree_oracle_first_s']=time.perf_counter()-t
            t=time.perf_counter(); exact=tree_exact(arr,x,bg); entry['tree_oracle_warm_s']=time.perf_counter()-t
            entry['local_accuracy_abs']=float(abs(exact.sum()-(score(model,key,x[None])[0]-score(model,key,bg).mean())))
            if dataset=='acs':
                t=time.perf_counter(); brute,values=exhaustive(model,key,x,bg);entry['exhaustive_s']=time.perf_counter()-t
                entry['oracle_coord_max_abs_diff']=float(np.max(np.abs(brute-exact)))
            else:
                # Hold excluded fields identical to foreground for both sides of the game.
                active=np.array([0,1,2,3,4,5,6,7]); fixed=np.tile(x,(len(bg),1)); fixed[:,active]=bg[:,active]
                a=tree_exact(arr,x,fixed)
                masks=np.array([sum(((j>>k)&1)<<int(f) for k,f in enumerate(active)) for j in range(1<<len(active))],dtype=np.uint32)
                vals=masks_game(model,key,x,fixed,masks); b=np.zeros(len(active))
                for k in range(len(active)):
                    bit=1<<k
                    for m in range(1<<len(active)):
                        if not m&bit:b[k]+=(vals[m|bit]-vals[m])/(len(active)*math.comb(len(active)-1,m.bit_count()))
                entry['reduced_oracle_coord_max_abs_diff']=float(np.max(np.abs(a[active]-b)))
                entry['excluded_max_abs']=float(np.max(np.abs(np.delete(a,active))))
        else:
            t=time.perf_counter(); exact,_=exhaustive(model,key,x,bg);entry['exhaustive_s']=time.perf_counter()-t
            entry['local_accuracy_abs']=float(abs(exact.sum()-(score(model,key,x[None])[0]-score(model,key,bg).mean())))
        samples=[]; unique=[]
        for i in range(12):
            t=time.perf_counter(); out,n=permutation(model,key,s['X'][dev[i%len(dev)]],bg,8,np.random.default_rng(i)); scores(out); samples.append(time.perf_counter()-t);unique.append(n)
        entry['permutation_P8_seconds']=samples;entry['unique_masks']=unique
        entry['latency_tier_ms']=int(np.ceil(np.quantile(samples,.95)*1000))
        try:
            expl=shap.KernelExplainer(lambda X:score(model,key,X),bg,link='identity')
            samples=[];errors=[]
            for i in range(4):
                np.random.seed(i);t=time.perf_counter();v=expl.shap_values(s['X'][dev[i]],nsamples=2*(d-1)*8,l1_reg=0);samples.append(time.perf_counter()-t);errors.append(abs(np.sum(v)-(score(model,key,s['X'][dev[i]][None])[0]-score(model,key,bg).mean())))
            entry['kernel_P8_seconds']=samples;entry['kernel_local_accuracy_abs_max']=float(max(errors))
        except Exception as e:entry['kernel_error']=repr(e)
        report['cells'][dataset+'_'+key]=entry
        print(dataset,key,entry,flush=True)
with open('artifacts/pilot.json','w') as f:json.dump(report,f,indent=2)
