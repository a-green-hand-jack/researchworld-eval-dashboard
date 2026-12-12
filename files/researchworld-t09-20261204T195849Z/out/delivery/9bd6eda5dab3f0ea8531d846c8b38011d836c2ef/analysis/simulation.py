#!/usr/bin/env python3
"""Single-assignment, paired design Monte Carlo for network GATE. See README."""
import argparse, json, gzip, time
from pathlib import Path
import numpy as np, pandas as pd, networkx as nx
from scipy.sparse import csr_matrix
from sklearn.ensemble import HistGradientBoostingRegressor
from scipy.stats import norm

SIGMA=1.; M=2.; Z95=norm.ppf(.975)

def graph(kind, seed):
    if kind.startswith('sbm') or kind.startswith('cross_'):
        k=12
        if kind.startswith('cross_'):
            _,ns,ds=kind.split('_'); size=int(ns)//k; d=22.45 if ds=='low' else float(ds); f=.30 if ds=='low' else .35*39/(.35*39+.02*440)
            p=f*d/(size-1); r=(1-f)*d/(size*(k-1))
        else:
            size=40; p,r={'sbm_local':(.35,.02),'sbm_mixed':(.18,.035),'sbm_dense':(.8,.2)}[kind]
        assert 0 <= p <= 1 and 0 <= r <= 1
        g=nx.stochastic_block_model([size]*k, [[p if i==j else r for j in range(k)] for i in range(k)], seed=seed)
        lab=np.repeat(np.arange(k),size)
    elif kind=='linked':
        k=12; size=96; g=nx.Graph(); g.add_nodes_from(range(k*size))
        for j in range(k):
            ids=range(j*size,(j+1)*size); g.add_edges_from((u,v) for u in ids for v in range(u+1,(j+1)*size))
            g.add_edge(j*size,((j+1)%k)*size+1)
        lab=np.repeat(np.arange(k),size)
    elif kind=='ba':
        g=nx.barabasi_albert_graph(480,10,seed=seed)
        comm=nx.community.louvain_communities(g,seed=seed,resolution=1)
        lab=np.empty(len(g),int)
        for j,c in enumerate(comm): lab[list(c)]=j
    elif kind=='snap':
        with gzip.open('data/facebook_combined.txt.gz','rt') as f: g=nx.read_edgelist(f,nodetype=int)
        g=nx.convert_node_labels_to_integers(g,ordering='sorted')
        comm=nx.community.louvain_communities(g,seed=seed,resolution=1)
        lab=np.empty(len(g),int)
        for j,c in enumerate(comm): lab[list(c)]=j
    else: raise ValueError(kind)
    A=nx.to_scipy_sparse_array(g,nodelist=range(len(g)),format='csr',dtype=float)
    deg=np.asarray(A.sum(axis=1)).ravel(); assert np.all(deg>0)
    return A,deg,lab

def units_matrix(A, labels):
    n=A.shape[0]; labels=np.asarray(labels); k=int(labels.max())+1
    mem=csr_matrix((np.ones(n),(np.arange(n),labels)),shape=(n,k))
    closed=(A@mem+mem).tocsr(); closed.data[:]=1
    return closed

def qvalues(A,deg,z):
    e=np.asarray(A@z).ravel()/deg
    q=np.where(z==1,e,1-e)
    e2=np.asarray(A@e).ravel()/deg
    q2=np.where(z==1,e2,1-e2)
    return q,q2

def mean_y(z,q,q2,scenario,h=None):
    s=2*z-1
    if scenario=='flat': return z.astype(float)
    if scenario=='affine': return z+s*(q-1)
    if scenario=='quadratic': return z+s*(q-1)+s*M/2*(q-1)**2
    if scenario=='cubic': return z+s*(q-1)+s*M/6*(q-1)**3
    if scenario=='bump_plus': return z+s*M/2*np.maximum(q-.75,0)**2
    if scenario=='bump_minus': return z-s*M/2*np.maximum(q-.75,0)**2
    if scenario=='heterogeneous': return z+s*(1+.5*h)*(q-1)
    if scenario=='wrongmap':
        x=.5*q+.5*q2
        return z+s*(x-1)
    raise ValueError(scenario)

def target(scenario):
    if scenario=='bump_plus': return 1+M*(1-.75)**2
    if scenario=='bump_minus': return 1-M*(1-.75)**2
    return 1.

def linear_fit(q,z,y,degree):
    n=len(y); weights=np.zeros(n); coefs=[]
    for arm in (0,1):
        ix=np.flatnonzero(z==arm)
        if len(ix)==0: return None
        x=q[ix]; X=np.vander(x,degree+1,increasing=True); v=np.ones(degree+1)
        # Endpoint identified if the evaluation functional is in the row space.
        w=np.linalg.lstsq(X.T,v,rcond=1e-11)[0]
        if np.linalg.norm(X.T@w-v)>1e-8: return None
        weights[ix]=w*(1 if arm else -1)
        coefs.append(np.linalg.lstsq(X,y[ix],rcond=1e-11)[0])
    return weights,coefs

def fit_predict(coefs,q,z):
    out=np.empty(len(q)); degree=len(coefs[0])-1
    for arm in (0,1):
        ix=z==arm; out[ix]=np.vander(q[ix],degree+1,increasing=True)@coefs[arm]
    return out

def interaction_fit(q,z,h,y):
    weights=np.zeros(len(y)); coefs=[]; target=np.array([1.,1.,0.,0.])
    for arm in (0,1):
        ix=z==arm
        if not ix.any(): return None
        X=np.column_stack([np.ones(ix.sum()),q[ix],h[ix],q[ix]*h[ix]])
        w=np.linalg.lstsq(X.T,target,rcond=1e-11)[0]
        if np.linalg.norm(X.T@w-target)>1e-8: return None
        weights[ix]=w*(1 if arm else -1)
        coefs.append(np.linalg.lstsq(X,y[ix],rcond=1e-11)[0])
    return weights,coefs

def diagnostic(q,z):
    fit=linear_fit(q,z,np.zeros(len(z)),1)
    if fit is None: return None
    w=fit[0]; D=[]; gaps=[]
    for arm in (0,1):
        ix=z==arm; wa=w[ix]*(1 if arm else -1)
        D.append(1-np.dot(wa,q[ix]**2)); gaps.append((1-np.max(q[ix]))**2)
    assert min(D)>-1e-7
    return (np.dot(w,w),M*sum(D)/2,M*sum(gaps)/2)

def run(kind,seed,reps,out,phase='primary',suite='auto'):
    A,deg,lab=graph(kind,seed); n=len(deg)
    graph_ids={'sbm_local':1,'sbm_mixed':2,'ba':3,'snap':4,'sbm_dense':5,'linked':6,'cross_480_12':7,'cross_960_12':8,'cross_960_22.45':9,'cross_960_low':10}
    base=918273+seed*1234+graph_ids[kind]
    partition_rng=np.random.default_rng(base); shuffled=partition_rng.permutation(lab)
    rng=np.random.default_rng(base+100000000 if phase=='primary' else base)
    if phase=='pilot': rng.permutation(lab)  # match the original debug stream
    design={'node':np.arange(n),'aligned':lab,'shuffled':shuffled}
    h=np.log(deg); h=(h-h.mean())/h.std() if h.std()>0 else np.zeros(n)
    units={d:units_matrix(A,x) for d,x in design.items()}
    stats=[]
    for name,l in design.items():
        C=units[name]; k=np.diff(C.indptr); within=np.asarray(A.multiply(l[:,None]==l).sum())/A.sum() if n<1000 else float(np.mean([np.mean(l[A.indices[A.indptr[i]:A.indptr[i+1]]]==l[i])*deg[i] for i in range(n)])/deg.mean())
        stats.append(dict(graph=kind,seed=seed,design=name,n=n,edges=int(A.nnz//2),deg_min=int(deg.min()),deg_mean=float(deg.mean()),deg_max=int(deg.max()),clusters=int(l.max()+1),cluster_min=int(np.bincount(l).min()),cluster_max=int(np.bincount(l).max()),within=within,expected_full_per_arm=float(np.exp2(-k.astype(float)).sum()),ht_noise_log10_rmse=float((np.logaddexp.reduce(k*np.log(2))+np.log(2*SIGMA**2)-2*np.log(n))/2/np.log(10))))
    rows=[]; exposures=[]
    scenarios=(['affine'] if kind.startswith('cross_') and suite=='auto' else ['affine','bump_plus','bump_minus'] if kind=='linked' else ['flat','affine','quadratic','cubic','bump_plus','bump_minus','wrongmap'] + (['heterogeneous'] if kind in ('ba','snap') else []))
    for rep in range(reps):
        coins=rng.integers(0,2,n); coins_test=rng.integers(0,2,n); eps=rng.normal(0,SIGMA,n)
        for designname,l in design.items():
            z=coins[l]; zt=coins_test[l]; C=units[designname]; k=np.diff(C.indptr)
            q,q2=qvalues(A,deg,z); qt,q2t=qvalues(A,deg,zt); dg=diagnostic(q,z)
            if rep==0:
                for arm in (0,1):
                    counts,_=np.histogram(q[z==arm],bins=np.linspace(0,1,21))
                    for bi,count in enumerate(counts): exposures.append(dict(graph=kind,seed=seed,rep=rep,design=designname,arm=arm,bin_lo=bi/20,bin_hi=(bi+1)/20,count=int(count),arm_n=int((z==arm).sum()),full=int(np.sum((z==arm)&(q==1)))))
            nr=np.asarray(C@(2*coins[:C.shape[1]]-1)).ravel(); full1=(nr==k); full0=(nr==-k)
            s3=nr+(nr**3-(3*k-2)*nr)/6
            s1=nr
            common=dict(graph=kind,seed=seed,rep=rep,design=designname,n=n,full1=int(full1.sum()),full0=int(full0.sum()),qmax=float(q.max()),V=dg[0] if dg else np.nan,B=dg[1] if dg else np.nan,B_gap=dg[2] if dg else np.nan)
            for sc in scenarios:
                mu=mean_y(z,q,q2,sc,h); y=mu+eps; mut=mean_y(zt,qt,q2t,sc,h); truth=target(sc)
                def add(method,est,pred=np.nan, status='ok',diag=False):
                    err=est-truth if np.isfinite(est) else np.nan
                    row=dict(common,scenario=sc,method=method,status=status,estimate=est,truth=truth,error=err,pred_rmse=pred)
                    if diag and dg and np.isfinite(est):
                        se=np.sqrt(dg[0]); row.update(plain_cover=abs(err)<=Z95*se,honest_cover=abs(err)<=dg[1]+Z95*se,plain_width=2*Z95*se,honest_width=2*(dg[1]+Z95*se))
                    rows.append(row)
                if np.any(z==0) and np.any(z==1):
                    means=[y[z==a].mean() for a in (0,1)]; add('diff',means[1]-means[0],np.sqrt(np.mean((np.where(zt,means[1],means[0])-mut)**2)))
                else: add('diff',np.nan,status='empty_arm')
                for degree,method in [(1,'linear'),(2,'quadratic')]:
                    fit=linear_fit(q,z,y,degree)
                    if fit:
                        w,coef=fit
                        # Off-support holdout predictions are not identified when the within-arm polynomial design is rank-deficient.
                        ranks=[np.linalg.matrix_rank(np.vander(q[z==a],degree+1,increasing=True)) for a in (0,1)]
                        pred=float(np.sqrt(np.mean((fit_predict(coef,qt,zt)-mut)**2))) if min(ranks)==degree+1 else np.nan
                        add(method,float(w@y),pred,diag=(degree==1))
                    else: add(method,np.nan,status='unidentified')
                if sc=='wrongmap':
                    x=.5*q+.5*q2; xt=.5*qt+.5*q2t; f=linear_fit(x,z,y,1)
                    if f: add('oracle_map',float(f[0]@y),float(np.sqrt(np.mean((fit_predict(f[1],xt,zt)-mut)**2))))
                    else: add('oracle_map',np.nan,status='unidentified')
                if sc=='heterogeneous':
                    f=interaction_fit(q,z,h,y)
                    if f:
                        pp=np.empty(n)
                        for arm in (0,1):
                            ix=zt==arm; pp[ix]=np.column_stack([np.ones(ix.sum()),qt[ix],h[ix],qt[ix]*h[ix]])@f[1][arm]
                        ranks=[np.linalg.matrix_rank(np.column_stack([np.ones((z==a).sum()),q[z==a],h[z==a],q[z==a]*h[z==a]])) for a in (0,1)]
                        pred=float(np.sqrt(np.mean((pp-mut)**2))) if min(ranks)==4 else np.nan
                        add('oracle_degree',float(f[0]@y),pred)
                    else: add('oracle_degree',np.nan,status='unidentified')
                # Fixed shallow learner, only on a representative panel, no endpoint tuning.
                if (kind in ('sbm_local','sbm_mixed','ba','snap') or suite=='full') and sc in ('affine','quadratic','cubic','bump_plus','wrongmap','heterogeneous') and rep<100:
                    if min((z==0).sum(),(z==1).sum())>=20:
                        models=[]
                        for arm in (0,1):
                            model=HistGradientBoostingRegressor(max_iter=60,max_leaf_nodes=7,min_samples_leaf=15,l2_regularization=1,learning_rate=.1,random_state=42).fit(q[z==arm,None],y[z==arm]); models.append(model)
                        est=models[1].predict([[1.]])[0]-models[0].predict([[1.]])[0]
                        pp=np.empty(n)
                        for arm in (0,1):
                            ix=zt==arm
                            if ix.any(): pp[ix]=models[arm].predict(qt[ix,None])
                        add('boost',est,float(np.sqrt(np.mean((pp-mut)**2))))
                    else: add('boost',np.nan,status='small_arm')
                # Calculate weights only for observed full exposure to avoid overflow.
                if np.any(k[full1|full0]>=1024):
                    add('HT',np.nan,status='numeric_overflow')
                else:
                    with np.errstate(over='ignore',invalid='ignore'):
                        ht=(np.dot(np.exp2(k[full1].astype(float)),y[full1])-np.dot(np.exp2(k[full0].astype(float)),y[full0]))/n
                    add('HT',float(ht) if np.isfinite(ht) else np.nan,status='ok' if np.isfinite(ht) else 'numeric_overflow')
                if full1.any() and full0.any():
                    def weighted(ix):
                        kk=k[ix].astype(float); ww=np.exp2(kk-kk.max()); return np.dot(ww,y[ix])/ww.sum()
                    add('Hajek',float(weighted(full1)-weighted(full0)))
                else: add('Hajek',np.nan,status='empty_exposure')
                add('SNIPE1',float(2*np.dot(y,s1)/n)); add('SNIPE3',float(2*np.dot(y,s3)/n))
        if (rep+1)%50==0: print(kind,seed,rep+1,flush=True)
    Path(out).mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(f'{out}/{kind}_{seed}.csv.gz',index=False,compression='gzip')
    Path(f'{out}/{kind}_{seed}_graph.json').write_text(json.dumps(stats,indent=2))
    pd.DataFrame(exposures).to_csv(f'{out}/{kind}_{seed}_exposure.csv',index=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--graph',required=True,choices=['sbm_local','sbm_mixed','sbm_dense','ba','snap','linked','cross_480_12','cross_960_12','cross_960_22.45','cross_960_low']); p.add_argument('--seed',type=int,required=True); p.add_argument('--reps',type=int,default=400); p.add_argument('--out',default='primary'); p.add_argument('--phase',choices=['primary','pilot'],default='primary'); p.add_argument('--suite',choices=['auto','full'],default='auto'); a=p.parse_args(); run(a.graph,a.seed,a.reps,a.out,a.phase,a.suite)
