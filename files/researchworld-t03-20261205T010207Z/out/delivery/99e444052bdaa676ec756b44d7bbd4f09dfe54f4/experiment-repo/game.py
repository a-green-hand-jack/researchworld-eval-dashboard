"""Original-field interventional game, exact grouped tree solver and samplers."""
import math
import numpy as np
from numba import njit
from scipy.special import expit

def score(model,key,X,probability=False):
    if key=='rf':return model.predict_proba(X)[:,1]
    if key=='gb':
        z=model.decision_function(X)
    else:
        # Exact untransformed binary MLP output, before sklearn's final sigmoid.
        h=model.steps[0][1].transform(X); net=model.steps[1][1]
        for w,b in zip(net.coefs_[:-1],net.intercepts_[:-1]): h=np.maximum(h@w+b,0)
        z=(h@net.coefs_[-1]+net.intercepts_[-1]).ravel()
    return expit(z) if probability else z

def masks_game(model,key,x,bg,masks,probability=False):
    # Each mask is a bit field; each coalition uses all background rows equally.
    d=len(x); bits=((np.asarray(masks,dtype=np.uint32)[:,None] >> np.arange(d,dtype=np.uint32)) & 1).astype(bool)
    rows=np.where(bits[:,None,:],x[None,None,:],bg[None,:,:]).reshape(-1,d)
    return score(model,key,rows,probability).reshape(len(bits),len(bg)).mean(axis=1)

def tree_arrays(model,key):
    trees=model.estimators_ if key=='rf' else model.estimators_[:,0]
    arrays=[]
    for est in trees:
        t=est.tree_
        val=t.value[:,0,:]
        v=(val[:,1]/val.sum(axis=1))/len(trees) if key=='rf' else val[:,0]*model.learning_rate
        arrays.append((t.children_left.astype(np.int32),t.children_right.astype(np.int32),t.feature.astype(np.int32),t.threshold.astype(np.float64),np.asarray(v,dtype=np.float64)))
    return arrays

@njit
def _walk(left,right,feature,threshold,value,node,x,b,pos,neg,out,weights):
    if left[node]<0:
        npos=0;nneg=0
        for i in range(len(x)):
            npos+=(pos>>i)&1; nneg+=(neg>>i)&1
        for i in range(len(x)):
            if (pos>>i)&1: out[i]+=value[node]*weights[npos-1,nneg]
            if (neg>>i)&1: out[i]-=value[node]*weights[npos,nneg-1]
        return
    f=feature[node]; l=left[node]; r=right[node]; thresh=threshold[node]
    xn=l if x[f]<=thresh else r; bn=l if b[f]<=thresh else r
    if xn==bn: _walk(left,right,feature,threshold,value,xn,x,b,pos,neg,out,weights)
    else:
        bit=1<<f
        if not (neg&bit): _walk(left,right,feature,threshold,value,xn,x,b,pos|bit,neg,out,weights)
        if not (pos&bit): _walk(left,right,feature,threshold,value,bn,x,b,pos,neg|bit,out,weights)

def tree_exact(arrays,x,bg):
    # sklearn tree predictors cast to float32 before threshold comparisons.
    x=np.asarray(x,dtype=np.float32).astype(np.float64)
    bg=np.asarray(bg,dtype=np.float32).astype(np.float64)
    d=len(x); weights=np.zeros((d+1,d+1))
    for a in range(d+1):
        for b in range(d+1-a): weights[a,b]=math.factorial(a)*math.factorial(b)/math.factorial(a+b+1)
    out=np.zeros(d)
    for arr in arrays:
        for b in bg:_walk(*arr,0,x,b,0,0,out,weights)
    return out/len(bg)

def exhaustive(model,key,x,bg,probability=False,chunk=128):
    d=len(x); m=1<<d
    vals=np.concatenate([masks_game(model,key,x,bg,np.arange(i,min(i+chunk,m)),probability) for i in range(0,m,chunk)])
    out=np.zeros(d)
    for j in range(d):
        bit=1<<j
        for mask in range(m):
            if not mask&bit:
                k=mask.bit_count(); out[j]+=(vals[mask|bit]-vals[mask])/(d*math.comb(d-1,k))
    return out,vals

def signed_top(v,k=3):
    v=np.asarray(v); order=np.lexsort((np.arange(len(v)),-np.abs(v)))[:k]
    return tuple(sorted((int(i),int(np.sign(v[i]))) for i in order))

def pair_masks(d,P,rng):
    paths=[]
    for _ in range(P):
        p=rng.permutation(d); pair=[]
        for order in (p,p[::-1]):
            mask=0; path=[mask]
            for j in order:mask|=1<<int(j);path.append(mask)
            pair.append((order,path))
        paths.append(pair)
    return paths

def permutation(model,key,x,bg,P,rng,probability=False):
    paths=pair_masks(len(x),P,rng); allm=[m for pair in paths for _,path in pair for m in path]
    unique, inv=np.unique(allm,return_inverse=True); v=masks_game(model,key,x,bg,unique,probability); vv=v[inv]; out=[]; ptr=0
    for pair in paths:
        pairvec=[]
        for order,path in pair:
            vvpath=vv[ptr:ptr+len(path)];ptr+=len(path); vec=np.zeros(len(x));vec[order]=np.diff(vvpath);pairvec.append(vec)
        out.append(np.mean(pairvec,axis=0))
    return np.asarray(out),len(unique)
