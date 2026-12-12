"""Pinned SHAP KernelExplainer and explicitly labeled regression comparators."""
import numpy as np
from scipy.special import comb
from game import masks_game,score
from vendor.leverage_sampling import CoalitionSampler

def solve(z,y,v0,v1,weights):
    d=z.shape[1]; P=np.eye(d)-np.ones((d,d))/d; delta=v1-v0
    residual=y-v0-delta*z.sum(axis=1)/d
    A=P@(z.T*weights)@z@P; b=P@(z.T*weights)@residual
    return np.linalg.lstsq(A,b,rcond=None)[0]+delta/d

def regression(model,key,x,bg,Q,rng,method):
    d=len(x); full=(1<<d)-1
    if method=='leverage':
        sampler=CoalitionSampler(d,np.ones(d-1),pairing_trick=True,random_state=int(rng.integers(2**32)));sampler.sample(Q)
        Z=sampler._sampled_coalitions_matrix; sizes=Z.sum(axis=1);valid=(sizes>0)&(sizes<d);z=Z[valid].astype(float);sizes=sizes[valid]
        probability=sampler._sampled_coalitions_probability[valid]
        weights=1/(comb(d,sizes)*sizes*(d-sizes)*probability)
    else:
        # Equal-probability complement pairs from the Shapley kernel.
        size=np.arange(1,d); p=1/(size*(d-size));p=p/p.sum();rows=[]
        for _ in range((Q-2)//2):
            k=rng.choice(size,p=p); z0=np.zeros(d,dtype=int);z0[rng.choice(d,k,replace=False)]=1;rows.extend((z0,1-z0))
        z=np.array(rows,float);weights=np.ones(len(z))
    masks=(z.astype(np.uint32)*(1<<np.arange(d,dtype=np.uint32))).sum(axis=1,dtype=np.uint32)
    unique, inverse=np.unique(np.r_[0,full,masks],return_inverse=True)
    vals=masks_game(model,key,x,bg,unique); values=vals[inverse];v0,v1=values[:2]; y=values[2:]
    phi=solve(z,y,v0,v1,weights)
    return phi,len(unique),len(unique)*len(bg)

def kernel(model,key,x,bg,Q,seed,timing=False):
    import shap,time
    rows=0
    def predictor(X):
        nonlocal rows
        rows+=len(X);return score(model,key,X)
    np.random.seed(seed); t=time.perf_counter();expl=shap.KernelExplainer(predictor,bg,link='identity');setup_seconds=time.perf_counter()-t
    # Setup includes evaluating the background. Report that separately.
    setup_rows=rows;rows=0
    phi=expl.shap_values(x,nsamples=Q-2,l1_reg=0,silent=True)
    result=(np.asarray(phi),rows,setup_rows)
    return (*result,setup_seconds) if timing else result
