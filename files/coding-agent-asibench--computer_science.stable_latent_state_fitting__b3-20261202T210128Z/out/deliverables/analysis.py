#!/usr/bin/env python
"""Order-dependent latent-regime analysis of categorical streams (hidden Markov model, pure NumPy/SciPy).

Model: K latent rows ("regimes"); matrix_a = row-to-row transition matrix A, matrix_b = per-row symbol
distribution B, vector_a = initial-row distribution pi (shared by all streams).  Everything (scaled
forward-backward, Baum-Welch EM, restarts, model selection, posterior weights) is implemented here.

Pipeline
  1. candidate grid K=1..16: many random + split-seeded EM restarts on the full data, leave-one-stream-out
     held-out likelihood, BIC, row-merge tests, row usage / assignment uncertainty / symbol-usage and
     local-ordering distinctness of the closest pair of rows.
  2. known-truth check: data simulated from fitted models of several sizes, same grid + same selection rule,
     to see how each criterion behaves (recovery of the generating size).
  3. choose K with the combined rule validated in (2), refit with independent restarts (fit_trace),
     write posterior weights, labels and diagnostics.
"""
import os
for _v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ.setdefault(_v,"1")

import json,time,sys,pickle
import numpy as np,pandas as pd
from multiprocessing import Pool
from scipy.optimize import linear_sum_assignment
# ---------------------------------------------------------------- EM core
def pack(seqs):
    S=len(seqs); T=max(len(s) for s in seqs)
    X=np.zeros((S,T),dtype=np.int64); mask=np.zeros((T,S),dtype=bool)
    for i,s in enumerate(seqs):
        X[i,:len(s)]=s; mask[:len(s),i]=True
    return X,mask

def fb(A,B,pi,X,mask):
    R,K,_=A.shape; S,T=X.shape
    e=np.ascontiguousarray(B[:,:,X].transpose(3,0,2,1))     # (T,R,S,K)
    m=np.ascontiguousarray(mask.transpose(1,0,2))           # (T,R,S)
    e=np.where(m[...,None],e,1.0)
    alpha=np.empty((T,R,S,K)); c=np.ones((T,R,S))
    a=pi[:,None,:]*e[0]; ct=np.where(m[0],a.sum(-1),1.0); c[0]=ct
    alpha[0]=np.where(m[0][...,None],a/ct[...,None],pi[:,None,:])
    for t in range(1,T):
        n=(alpha[t-1]@A)*e[t]; ct=np.where(m[t],n.sum(-1),1.0)
        alpha[t]=np.where(m[t][...,None],n/ct[...,None],alpha[t-1]); c[t]=ct
    beta=np.ones((T,R,S,K)); AT=A.transpose(0,2,1)
    for t in range(T-2,-1,-1):
        nb=((e[t+1]*beta[t+1])@AT)/c[t+1][...,None]
        beta[t]=np.where(m[t+1][...,None],nb,1.0)
    ll_seq=np.log(c).sum(0)
    return alpha,beta,c,e,m,ll_seq

def em_step(A,B,pi,X,mask,floor=1e-10):
    R,K,M=B.shape
    alpha,beta,c,e,m,ll_seq=fb(A,B,pi,X,mask)
    gamma=alpha*beta*m[...,None]
    w=m[1:]/c[1:]
    xi=A*np.einsum('trsi,trsj->rij',alpha[:-1]*w[...,None],(e*beta)[1:],optimize=True)
    Xt=np.broadcast_to(X.T[:,None,:],m.shape)
    Bn=np.zeros((R,K,M))
    for r in range(R):
        xf=Xt[:,r,:].reshape(-1); gf=gamma[:,r].reshape(-1,K)
        for k in range(K):
            Bn[r,k]=np.bincount(xf,weights=gf[:,k],minlength=M)
    pin=gamma[0].sum(1)
    An=np.maximum(xi,floor); An/=An.sum(2,keepdims=True)
    Bn=np.maximum(Bn,floor); Bn/=Bn.sum(2,keepdims=True)
    pin=np.maximum(pin,floor); pin/=pin.sum(1,keepdims=True)
    return An,Bn,pin,ll_seq.sum(1),gamma

def fit_batch(A,B,pi,X,mask,iters=400,tol=1e-7):
    R=A.shape[0]; N=mask.sum((1,2)).astype(float)
    A,B,pi=A.copy(),B.copy(),pi.copy()
    prev=np.full(R,-np.inf); active=np.ones(R,bool); traces=[[] for _ in range(R)]
    for it in range(iters):
        An,Bn,pin,ll,_=em_step(A,B,pi,X,mask)
        for r in np.where(active)[0]: traces[r].append(ll[r]/N[r])
        A=np.where(active[:,None,None],An,A); B=np.where(active[:,None,None],Bn,B); pi=np.where(active[:,None],pin,pi)
        conv=(np.abs(ll-prev)/N<tol)&(it>5)
        active&=~conv; prev=ll
        if not active.any(): break
    ll_seq=fb(A,B,pi,X,mask)[-1]
    return [dict(A=A[r],B=B[r],pi=pi[r],ll=ll_seq[r].sum(),ll_seq=ll_seq[r],N=N[r],trace=np.array(traces[r]),
                 n_iter=len(traces[r])) for r in range(R)]

def init_random(K,X,mask1,rng,M=32,stick=0.5):
    cnt=np.bincount(X[mask1.T],minlength=M)+1.0; marg=cnt/cnt.sum()
    B=rng.dirichlet(np.ones(M)*0.5,size=K)*0.7+0.3*marg
    A=stick*np.eye(K)+(1-stick)*rng.dirichlet(np.ones(K),size=K); A/=A.sum(1,keepdims=True)
    return A,B,rng.dirichlet(np.ones(K)*5)

def init_split(par,rng):
    A,B,pi=par['A'],par['B'],par['pi']; K=len(pi); M=B.shape[1]
    j=int(rng.integers(K)) if rng.random()<0.5 else int(np.argmax(pi))
    Bn=np.vstack([B,B[j]*np.exp(rng.normal(0,0.5,M))]); Bn[j]=B[j]*np.exp(rng.normal(0,0.5,M)); Bn/=Bn.sum(1,keepdims=True)
    An=np.zeros((K+1,K+1)); An[:K,:K]=A; An[K,:K]=A[j]; An[:K,K]=A[:,j]*0.5; An[:K,j]*=0.5; An[K,K]=A[j,j]
    An=An*np.exp(rng.normal(0,0.2,An.shape)); An/=An.sum(1,keepdims=True)
    pin=np.append(pi,pi[j]*0.5); pin[j]*=0.5; pin/=pin.sum()
    return An,Bn,pin

def stationary(A):
    w=np.ones(len(A))/len(A)
    for _ in range(3000): w=w@A
    return w/w.sum()

def init_merge(par,i,j):
    A,B,pi=par['A'],par['B'],par['pi']; K=len(pi)
    w=stationary(A); wi,wj=w[i]/(w[i]+w[j]),w[j]/(w[i]+w[j])
    keep=[k for k in range(K) if k not in (i,j)]
    Bn=np.vstack([B[keep],wi*B[i]+wj*B[j]])
    Ar=np.vstack([A[keep],(wi*A[i]+wj*A[j])[None]])
    A2=np.hstack([Ar[:,keep],(Ar[:,i]+Ar[:,j])[:,None]]); A2/=A2.sum(1,keepdims=True)
    pin=np.append(pi[keep],pi[i]+pi[j])
    return A2,Bn,pin

def stack(inits):
    return (np.stack([i[0] for i in inits]),np.stack([i[1] for i in inits]),np.stack([i[2] for i in inits]))

# ----------------------------------------------------------------------------------------------
# configuration / data
# ----------------------------------------------------------------------------------------------
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.join(HERE,'data'); OUT=os.path.join(HERE,'results')
NPROC=int(os.environ.get('ANALYSIS_NPROC','4'))
CACHE=os.environ.get('ANALYSIS_CACHE')            # optional dir for development caching only
M=32
KS=list(range(1,17))

def cached(name,fn):
    if CACHE:
        p=os.path.join(CACHE,name+'.pkl')
        if os.path.exists(p): return pickle.load(open(p,'rb'))
    r=fn()
    if CACHE: pickle.dump(r,open(os.path.join(CACHE,name+'.pkl'),'wb'))
    return r

def load():
    meta=json.load(open(os.path.join(DATA,'metadata.json')))
    labels={a['symbol']:a['label'] for a in meta['alphabet']}
    df=pd.read_csv(os.path.join(DATA,'sequences.csv')).sort_values('global_index').reset_index(drop=True)
    ids=list(dict.fromkeys(df.sequence_id))
    seqs=[df[df.sequence_id==i].sort_values('position').symbol.values for i in ids]
    return df,ids,seqs,labels

def make_ds(seqs):
    X,M1=pack(seqs)
    return dict(seqs=seqs,X=X,M1=M1,N=int(M1.sum()),S=len(seqs),lens=[len(s) for s in seqs])

def n_free(K): return (K-1)+K*(K-1)+K*(M-1)

def js(p,q):
    m=0.5*(p+q)
    f=lambda a,b: np.sum(np.where(a>0,a*np.log(np.maximum(a,1e-300)/np.maximum(b,1e-300)),0.0))
    return 0.5*f(p,m)+0.5*f(q,m)

def row_distances(par):
    """pairwise JS divergence between rows: emission rows B_i (symbol usage) and next-symbol predictive
    rows (A B)_i (local ordering behaviour: what tends to follow while in row i)."""
    A,B=par['A'],par['B']; K=len(A); P=A@B
    De=np.zeros((K,K)); Do=np.zeros((K,K))
    for i in range(K):
        for j in range(i+1,K):
            De[i,j]=De[j,i]=js(B[i],B[j]); Do[i,j]=Do[j,i]=js(P[i],P[j])
    return De,Do

def full_mask(ds,R): return np.broadcast_to(ds['M1'][None],(R,)+ds['M1'].shape).copy()

# ----------------------------------------------------------------------------------------------
# parallel jobs
# ----------------------------------------------------------------------------------------------
def job_full(a):
    ds,K,seed,nr,init_pars=a
    X,M1=ds['X'],ds['M1']
    rng=np.random.default_rng(seed)
    inits=[init_random(K,X,M1,rng) for _ in range(nr)] if init_pars is None else init_pars
    A,B,pi=stack(inits)
    return K,fit_batch(A,B,pi,X,full_mask(ds,len(inits)),iters=400,tol=1e-7)

def job_cv(a):
    ds,K,seed,ncv=a
    X,M1,S=ds['X'],ds['M1'],ds['S']
    rng=np.random.default_rng(seed); R=S*ncv
    A,B,pi=stack([init_random(K,X,M1,rng) for _ in range(R)])
    mask=np.empty((R,)+M1.shape,bool); test=np.zeros_like(mask)
    for r in range(R):
        f=r//ncv; mask[r]=M1; mask[r][:,f]=False; test[r][:,f]=M1[:,f]
    fits=fit_batch(A,B,pi,X,mask,iters=300,tol=1e-6)
    Ab,Bb,pb=stack([(f_['A'],f_['B'],f_['pi']) for f_ in fits])
    ho=fb(Ab,Bb,pb,X,test)[-1]
    out=[]
    for f in range(S):
        rb=max([r for r in range(R) if r//ncv==f],key=lambda r:fits[r]['ll'])
        out.append(dict(fold=f,heldout_ll=ho[rb,f],heldout_n=ds['lens'][f]))
    return K,out

def job_merge(a):
    ds,K,par,pairs=a
    A,B,pi=stack([init_merge(par,i,j) for i,j in pairs])
    fits=fit_batch(A,B,pi,ds['X'],full_mask(ds,len(pairs)),iters=300,tol=1e-7)
    return K,[(p,f_['ll']) for p,f_ in zip(pairs,fits)]

def run_grid(ds,ks,nr,nsplit,ncv,seed,pool,tag=''):
    t0=time.time()
    kmin=min(ks)
    ra=[(K,pool.apply_async(job_full,((ds,K,seed+K,nr,None),))) for K in sorted(ks,reverse=True)]
    ca=[(K,pool.apply_async(job_cv,((ds,K,seed+500+K,ncv),))) for K in sorted(ks,reverse=True)]
    full={}
    for K,a in ra: full[K]=a.get()[1]
    best={K:max(f,key=lambda r:r['ll']) for K,f in full.items()}
    sj=[]
    for K in ks:
        if K-1 in best and K>1:
            rng=np.random.default_rng(seed+900+K)
            sj.append((ds,K,seed+900+K,nsplit,[init_split(best[K-1],rng) for _ in range(nsplit)]))
    for K,fits in pool.map(job_full,sorted(sj,key=lambda j:-j[1]),chunksize=1): full[K]=full[K]+fits
    best={K:max(f,key=lambda r:r['ll']) for K,f in full.items()}
    mj=[]
    for K in ks:
        if K>1:
            De,Do=row_distances(best[K]); D=De+Do
            pr=sorted([(D[i,j],i,j) for i in range(K) for j in range(i+1,K)])[:3]
            mj.append((ds,K,best[K],[(i,j) for _,i,j in pr]))
    merges=dict(pool.map(job_merge,sorted(mj,key=lambda j:-j[1]),chunksize=1))
    cv={K:a.get()[1] for K,a in ca}
    print('  grid%s done in %.0fs'%(tag,time.time()-t0),flush=True)
    return dict(full=full,cv=cv,merges=merges,N=ds['N'])

def posterior(par,ds):
    """smoothed row posteriors (T,S,K), expected transition counts, per-position log predictive scale."""
    A,B,pi=par['A'][None],par['B'][None],par['pi'][None]
    al,be,c,e,m,ll_seq=fb(A,B,pi,ds['X'],full_mask(ds,1))
    m=m[:,0]; gamma=(al*be)[:,0]*m[...,None]
    w=(m[1:]/c[1:,0])
    xi=par['A']*np.einsum('tsi,tsj->ij',al[:-1,0]*w[...,None],(e*be)[1:,0],optimize=True)
    return gamma,xi,np.log(c[:,0])*m,ll_seq[0]

def summarize(ds,grid):
    """per-candidate table of fit, held-out, usage, uncertainty, distinctness and merge diagnostics."""
    rows=[]; N=ds['N']; prev=None
    for K in sorted(grid['full']):
        fits=sorted(grid['full'][K],key=lambda r:-r['ll']); b=fits[0]
        cv=grid['cv'][K]; ho=np.array([c['heldout_ll'] for c in cv]); hn=np.array([c['heldout_n'] for c in cv],float)
        gamma,_,_,_=posterior(b,ds); gv=gamma[ds['M1']]
        H=-(gv*np.log(np.maximum(gv,1e-12))).sum(1)
        r=dict(K=K,n_free=n_free(K),ll=b['ll'],mean_ll=b['ll']/N,bic=-2*b['ll']+n_free(K)*np.log(N),
               aic=-2*b['ll']+2*n_free(K),cv=ho.sum()/hn.sum(),n_best=int(sum(abs(f['ll']-b['ll'])/N<1e-4 for f in fits)),
               n_restarts=len(fits),min_occ=gv.mean(0).min(),mean_entropy=H.mean(),frac_conf=(gv.max(1)>0.9).mean())
        if K>1:
            De,Do=row_distances(b); np.fill_diagonal(De,np.inf); np.fill_diagonal(Do,np.inf)
            r.update(min_de=De.min(),min_do=Do.min())
            ml=grid['merges'][K]; r['merge_loss']=min(b['ll']-l for _,l in ml)
        else: r.update(min_de=np.nan,min_do=np.nan,merge_loss=np.nan)
        if prev is not None:
            d=ho/hn-prev['ho']/prev['hn']
            r.update(d_ll=b['ll']-prev['ll'],d_cv=r['cv']-prev['cv'],cv_pos=int((d>0).sum()),
                     cv_t=d.mean()/(d.std(ddof=1)/np.sqrt(len(d))+1e-12),d_params=n_free(K)-n_free(K-1))
        else: r.update(d_ll=np.nan,d_cv=np.nan,cv_pos=np.nan,cv_t=np.nan,d_params=np.nan)
        prev=dict(ll=b['ll'],cv=r['cv'],ho=ho,hn=hn); rows.append(r)
    return pd.DataFrame(rows)

# ----------------------------------------------------------------------------------------------
# selection rules
# ----------------------------------------------------------------------------------------------
MIN_OCC=0.03          # a row is "nontrivially used" when it carries >=3% of the posterior mass
MIN_DE,MIN_DO=0.12,0.08   # nearest-row JS divergence in symbol usage / next-symbol (ordering) behaviour

def _consecutive(tab,ok):
    """largest K such that every candidate from the smallest one up to K satisfies ok(row)."""
    best=int(tab.K.iloc[0])
    for _,r in tab.iloc[1:].iterrows():
        if ok(r): best=int(r.K)
        else: break
    return best

RULES={
 'bic':       lambda t: int(t.K[t.bic.idxmin()]),
 'cv_max':    lambda t: int(t.K[t.cv.idxmax()]),
 'cv_gain':   lambda t: _consecutive(t,lambda r: r.cv_pos>=5 and r.cv_t>2),
 'merge_aic': lambda t: _consecutive(t,lambda r: r.merge_loss>=r.d_params),
 'distinct':  lambda t: _consecutive(t,lambda r: r.min_de>=MIN_DE and r.min_do>=MIN_DO and r.min_occ>=MIN_OCC),
}
RULES['structure']=lambda t: _consecutive(t,lambda r: r.merge_loss>=r.d_params and r.min_de>=MIN_DE and r.min_do>=MIN_DO
                                          and r.min_occ>=MIN_OCC)

def simulate(par,lens,rng):
    A,B,pi=par['A'],par['B'],par['pi']; K=len(pi); out=[]
    cA=np.cumsum(A,1); cB=np.cumsum(B,1)
    for n in lens:
        z=np.empty(n,int); x=np.empty(n,int)
        z[0]=min(np.searchsorted(np.cumsum(pi),rng.random()),K-1)
        u=rng.random(n); v=rng.random(n)
        for t in range(n):
            if t>0: z[t]=min(np.searchsorted(cA[z[t-1]],u[t]),K-1)
            x[t]=min(np.searchsorted(cB[z[t]],v[t]),M-1)
        out.append(x)
    return out

# ----------------------------------------------------------------------------------------------
# final fit and outputs
# ----------------------------------------------------------------------------------------------
def match_rows(pa,pb):
    """permutation p such that pb row p[i] corresponds to pa row i (Hungarian on emission rows)."""
    D=np.array([[np.abs(pa['B'][i]-pb['B'][j]).sum() for j in range(len(pb['pi']))] for i in range(len(pa['pi']))])
    _,c=linear_sum_assignment(D); return c

def permute(par,p):
    return dict(par,A=par['A'][np.ix_(p,p)],B=par['B'][p],pi=par['pi'][p])

def job_final(a):
    ds,K,seed,nr=a
    return job_full((ds,K,seed,nr,None))[1]

def write_csv(df,name): df.to_csv(os.path.join(OUT,name),index=False,float_format='%.10g')

def final_stage(ds,K,grid,pool,labels,ids,df):
    N=ds['N']; os.makedirs(OUT,exist_ok=True)
    nf=12
    a1=pool.apply_async(job_final,((ds,K,424242,nf),)); a2=pool.apply_async(job_final,((ds,K,737373,nf),))
    runs=a1.get(); runs2=a2.get()
    grid_best=max(grid['full'][K],key=lambda r:r['ll'])
    cand=max(runs,key=lambda r:r['ll'])
    note='final model = best of %d independent restarts'%nf
    if grid_best['ll']>cand['ll']+1e-4*N:     # keep the best optimum found anywhere for this K
        note='grid-search optimum (higher likelihood than all final restarts) used as final model'
        cand=grid_best
    par=cand
    gamma,xi,logc,ll_seq=posterior(par,ds)
    occ=gamma.sum((0,1))/N
    order=np.argsort(-occ); par=permute(par,order); gamma=gamma[...,order]; xi=xi[np.ix_(order,order)]
    runs_o=[permute(r,match_rows(par,r)) for r in runs]; runs2_o=[permute(r,match_rows(par,r)) for r in runs2]
    # ---- position-level arrays in global_index order
    pos=[]; W=np.zeros((N,K)); ch=0
    sid_of=df.sequence_id.values; posn=df.position.values
    # df is sorted by global_index; sequence blocks are contiguous and ordered by position
    start=0
    for s,sid in enumerate(ids):
        n=ds['lens'][s]; W[start:start+n]=gamma[:n,s]; start+=n
    assert start==N
    W=np.maximum(W,0); W/=W.sum(1,keepdims=True)
    lab=W.argmax(1)
    np.save(os.path.join(OUT,'local_weights.npy'),W)
    write_csv(pd.DataFrame(dict(sequence_id=df.sequence_id,position=df.position,global_index=df.global_index,label=lab)),'local_assignments.csv')
    A,B,pi=par['A'],par['B'],par['pi']
    write_csv(pd.DataFrame([(i,j,A[i,j]) for i in range(K) for j in range(K)],columns=['row','column','value']),'matrix_a.csv')
    write_csv(pd.DataFrame([(i,s,labels[s],B[i,s]) for i in range(K) for s in range(M)],columns=['row','symbol','symbol_label','value']),'matrix_b.csv')
    write_csv(pd.DataFrame(dict(row=np.arange(K),value=pi)),'vector_a.csv')
    # ---- neighbour (row-to-next-row) summary from expected transition counts at the final parameters
    J=xi/xi.sum(); wrow=J.sum(1)
    write_csv(pd.DataFrame([(i,j,wrow[i],J[i,j],J[i,j]/wrow[i]) for i in range(K) for j in range(K)],
                           columns=['row','column','weight','joint_fraction','conditional_value']),'neighbor_summary.csv')
    # ---- fit trace (independent restarts of the chosen K)
    tr=[]
    for r,run in enumerate(runs):
        o=run['trace']; rc=np.r_[0.0,np.diff(o)/np.abs(o[:-1])]
        tr+= [(r,s+1,o[s],rc[s]) for s in range(len(o))]
    write_csv(pd.DataFrame(tr,columns=['run','step','objective','relative_change']),'fit_trace.csv')
    # ---- stream diagnostics
    Hrow=-(W*np.log(np.maximum(W,1e-300))).sum(1)
    sd=[]; start=0
    for s,sid in enumerate(ids):
        n=ds['lens'][s]; sl=slice(start,start+n); start+=n
        cnt=np.bincount(lab[sl],minlength=K)
        sd.append((sid,n,ll_seq[s]/n,Hrow[sl].mean(),cnt.max()/n))
    write_csv(pd.DataFrame(sd,columns=['sequence_id','n_positions','mean_objective','weight_entropy_mean','dominant_label_fraction']),'stream_diagnostics.csv')
    info=dict(par=par,W=W,lab=lab,xi=xi,runs=runs_o,runs2=runs2_o,occ=W.mean(0),note=note,ll_seq=ll_seq,Hrow=Hrow,J=J,wrow=wrow,grid_best_ll=grid_best['ll'])
    return info

def build_diagnostics(ds,K,tab,info,sim_rows,rule_name,chosen_rules):
    par=info['par']; A,B,pi=par['A'],par['B'],par['pi']; W=info['W']; N=ds['N']
    runs=info['runs']; runs2=info['runs2']
    lls=np.array([r['ll'] for r in runs])/N; lls2=np.array([r['ll'] for r in runs2])/N
    best=int(np.argmax(lls)); best2=int(np.argmax(lls2))
    # reproducibility: independent second batch of restarts, aligned to the final model
    p2=runs2[best2]
    gam2,_,_,_=posterior(p2,ds); W2=np.zeros_like(W); st=0
    for s in range(ds['S']):
        n=ds['lens'][s]; W2[st:st+n]=gam2[:n,s]; st+=n
    tr_ok=all(np.all(np.diff(r['trace'])>=-1e-9) for r in runs)
    J=info['J']; wrow=info['wrow']
    cond=J/wrow[:,None]
    stat=stationary(A)
    D=dict(
      chosen_K=K,selection_rule=rule_name,rule_choices=chosen_rules,final_model_note=info['note'],
      normalization=dict(max_abs_rowsum_err_A=float(np.abs(A.sum(1)-1).max()),max_abs_rowsum_err_B=float(np.abs(B.sum(1)-1).max()),
          abs_sum_err_vector_a=float(abs(pi.sum()-1)),max_abs_rowsum_err_weights=float(np.abs(W.sum(1)-1).max()),
          neighbor_joint_sum_err=float(abs(J.sum()-1)),all_finite=bool(all(np.isfinite(x).all() for x in (A,B,pi,W,J))),
          min_value=float(min(A.min(),B.min(),pi.min(),W.min()))),
      fit_trace=dict(n_runs=len(runs),objective_monotone_all_runs=bool(tr_ok),best_run=best,
          final_objective_per_run=[float(x) for x in lls],n_runs_within_tol_of_best=int((lls>=lls.max()-1e-4).sum()),
          steps_per_run=[int(len(r['trace'])) for r in runs],final_rel_change_best=float(np.diff(runs[best]['trace'])[-1]/abs(runs[best]['trace'][-2]))),
      reproducibility=dict(best_ll_batch1=float(lls.max()),best_ll_batch2=float(lls2.max()),abs_diff_best_ll=float(abs(lls.max()-lls2.max())),
          n_runs_within_tol_of_best_batch2=int((lls2>=lls2.max()-1e-4).sum()),
          max_abs_diff_A_aligned=float(np.abs(A-p2['A']).max()),mean_abs_diff_A_aligned=float(np.abs(A-p2['A']).mean()),
          mean_abs_diff_B_aligned=float(np.abs(B-p2['B']).mean()),max_abs_diff_B_aligned=float(np.abs(B-p2['B']).max()),
          mean_abs_weight_diff=float(np.abs(W-W2).mean()),label_agreement=float((W.argmax(1)==W2.argmax(1)).mean())),
      consistency=dict(max_abs_A_minus_conditional=float(np.abs(A-cond).max()),
          max_abs_occupancy_minus_rowweight=float(np.abs(info['occ']-wrow).max()),
          max_abs_stationary_minus_occupancy=float(np.abs(stat-info['occ']).max()),
          labels_equal_weight_argmax=bool((info['lab']==W.argmax(1)).all()),
          total_loglik_from_trace=float(runs[best]['trace'][-1]*N),total_loglik_forward=float(info['ll_seq'].sum()),
          grid_best_mean_ll=float(info['grid_best_ll']/N),final_mean_ll=float(info['ll_seq'].sum()/N),
          mean_weight_entropy=float(info['Hrow'].mean()),frac_positions_max_weight_gt_0_9=float((W.max(1)>0.9).mean()),
          n_rows_used_label=int((np.bincount(info['lab'],minlength=K)>0).sum()),
          min_row_occupancy=float(info['occ'].min())),
    )
    return D

def make_figure(ds,K,tab,info,diag,simdf,path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    par=info['par']; ks=tab.K.values
    C=dict(a='#2a6f97',b='#d1495b',c='#6a994e',d='#8d6a9f',g='#888888')
    fig,ax=plt.subplots(3,3,figsize=(16,13))
    a=ax[0,0]; a.plot(ks,tab.mean_ll,'o-',c=C['a'],label='training (best restart)'); a.plot(ks,tab.cv,'s-',c=C['b'],label='held-out stream (LOSO CV)')
    a.axvline(K,c=C['g'],ls='--'); a.set_xlabel('rows K'); a.set_ylabel('mean log-lik / symbol'); a.set_title('fit vs granularity'); a.legend(fontsize=8)
    a=ax[0,1]; a.plot(ks,tab.bic-tab.bic.min(),'o-',c=C['d']); a.axvline(K,c=C['g'],ls='--'); a.set_xlabel('rows K'); a.set_ylabel('BIC - min BIC')
    a.set_title('BIC (compactness only; argmin K=%d)'%int(tab.K[tab.bic.idxmin()])); a.set_ylim(-50,1500)
    a=ax[0,2]; a.plot(ks[1:],tab.d_ll[1:],'o-',c=C['a'],label='train gain (nats)'); a.plot(ks[1:],tab.d_params[1:]/2*np.log(ds['N'])/10,'--',c=C['g'],label='BIC penalty / 10')
    a.plot(ks[1:],tab.d_params[1:],':',c=C['b'],label='AIC penalty (# new params)'); a.set_yscale('log'); a.axvline(K,c=C['g'],ls='--')
    a.set_xlabel('rows K'); a.set_title('marginal fit gain of the K-th row'); a.legend(fontsize=8)
    a=ax[1,0]; a.plot(ks[1:],tab.merge_loss[1:],'o-',c=C['c'],label='loss from merging closest pair (nats)'); a.plot(ks[1:],tab.d_params[1:],':',c=C['b'],label='# params removed')
    a.set_yscale('log'); a.axvline(K,c=C['g'],ls='--'); a.set_xlabel('rows K'); a.legend(fontsize=8); a.set_title('is each row worth keeping?')
    a=ax[1,1]; a.plot(ks[1:],tab.min_de[1:],'o-',c=C['a'],label='nearest-row JS, symbol usage'); a.plot(ks[1:],tab.min_do[1:],'s-',c=C['b'],label='nearest-row JS, next-symbol (ordering)')
    a.plot(ks,tab.min_occ,'^-',c=C['c'],label='min row occupancy'); a.axhline(MIN_DE,c=C['a'],ls=':'); a.axhline(MIN_DO,c=C['b'],ls=':'); a.axvline(K,c=C['g'],ls='--')
    a.set_xlabel('rows K'); a.legend(fontsize=8); a.set_title('distinctness / usage (dotted = thresholds)')
    a=ax[1,2]; a.plot(ks,tab.mean_entropy,'o-',c=C['d'],label='mean posterior entropy (nats)'); a.plot(ks,1-tab.frac_conf,'s-',c=C['b'],label='frac. positions with max weight<0.9')
    a.axvline(K,c=C['g'],ls='--'); a.set_xlabel('rows K'); a.legend(fontsize=8); a.set_title('assignment uncertainty')
    a=ax[2,0]
    for i,r in enumerate(info['runs']): a.plot(np.arange(1,len(r['trace'])+1),r['trace'],lw=1,c=C['a'] if i else C['b'])
    lo=min(r['trace'][-1] for r in info['runs']); a.set_ylim(lo-0.02,max(r['trace'][-1] for r in info['runs'])+0.005); a.set_xscale('log')
    a.set_xlabel('EM step'); a.set_ylabel('mean log-lik / symbol'); a.set_title('fit traces: %d restarts, K=%d'%(len(info['runs']),K))
    a=ax[2,1]; im=a.imshow(par['A'],cmap='viridis',vmin=0,vmax=1); a.set_title('matrix A (row -> column)'); a.set_xlabel('column'); a.set_ylabel('row')
    a.set_xticks(range(K)); a.set_yticks(range(K)); plt.colorbar(im,ax=a,fraction=0.046)
    a=ax[2,2]; im=a.imshow(par['B'],cmap='magma',aspect='auto'); a.set_title('matrix B (row x symbol)'); a.set_xlabel('symbol'); a.set_ylabel('row'); a.set_yticks(range(K)); plt.colorbar(im,ax=a,fraction=0.046)
    fig.suptitle('K=%d chosen (grid K=1..%d); known-truth check: %s'%(K,ks.max(),'; '.join('true %d -> structure rule %s, BIC %s'%(t,sorted(set(g.structure)),sorted(set(g.bic))) for t,g in simdf.groupby('true_K'))),fontsize=10)
    fig.tight_layout(); fig.savefig(path,dpi=110); plt.close(fig)

def main():
    t0=time.time(); os.makedirs(OUT,exist_ok=True)
    df,ids,seqs,labels=load(); ds=make_ds(seqs); N=ds['N']
    with Pool(NPROC) as pool:
        grid=cached('grid',lambda: run_grid(ds,KS,12,6,4,20260,pool))
        tab=summarize(ds,grid)
        choices={k:f(tab) for k,f in RULES.items()}
        K=choices['structure']
        print('rule choices:',choices,flush=True)
        # ---- known-truth check: simulate from fitted models, run the same grid + rules
        best={k:max(f,key=lambda r:r['ll']) for k,f in grid['full'].items()}
        truths=sorted({max(3,K-4),max(3,K-2),K}); reps=int(os.environ.get('ANALYSIS_SIM_REPS','2'))
        def run_sims():
            out=[]
            for Kt in truths:
                for rep in range(reps):
                    rng=np.random.default_rng(100*Kt+rep)
                    sds=make_ds(simulate(best[Kt],ds['lens'],rng))
                    ksim=list(range(max(2,K-5),K+3))
                    sg=run_grid(sds,ksim,8,3,3,7000+100*Kt+rep,pool,tag=' sim true K=%d rep=%d'%(Kt,rep))
                    st=summarize(sds,sg)
                    # parameter recovery at the true size (aligned)
                    fb_=max(sg['full'][Kt],key=lambda r:r['ll']); pm=match_rows(best[Kt],fb_)
                    pr=permute(fb_,pm)
                    rec=dict(true_K=Kt,rep=rep,mean_abs_err_A=float(np.abs(pr['A']-best[Kt]['A']).mean()),mean_abs_err_B=float(np.abs(pr['B']-best[Kt]['B']).mean()),
                             ll_gap_vs_truth=float((fb_['ll']-score_truth(best[Kt],sds))/ds['N']))
                    rec.update({k:f(st) for k,f in RULES.items()}); out.append((rec,st))
            return out
        sims=cached('sims',run_sims)
        simdf=pd.DataFrame([r for r,_ in sims])
        print(simdf.to_string(),flush=True)
        info=final_stage(ds,K,grid,pool,labels,ids,df)
    # ---- candidate tables
    cs=pd.DataFrame(dict(candidate=tab.K,n_free_values=tab.n_free,objective=tab.mean_ll,criterion=tab.bic,chosen=(tab.K==K).astype(int)))
    write_csv(cs,'candidate_summary.csv')
    write_csv(tab,'candidate_details.csv'); write_csv(simdf,'known_truth_check.csv')
    simtabs=pd.concat([st.assign(true_K=r['true_K'],rep=r['rep']) for r,st in sims]); write_csv(simtabs,'known_truth_tables.csv')
    diag=build_diagnostics(ds,K,tab,info,simdf,'structure',choices)
    diag['known_truth_check']=simdf.to_dict('records')
    prof=[]
    par=info['par']; De,Do=row_distances(par)
    for i in range(K):
        d1=np.where(np.arange(K)==i,np.inf,De[i]); d2=np.where(np.arange(K)==i,np.inf,Do[i])
        prof.append(dict(row=i,occupancy=info['occ'][i],self_transition=par['A'][i,i],initial=par['pi'][i],nearest_row_symbol_usage=int(d1.argmin()),js_symbol_usage=d1.min(),
                         nearest_row_ordering=int(d2.argmin()),js_ordering=d2.min(),top_symbols=' '.join(str(s) for s in np.argsort(-par['B'][i])[:5])))
    write_csv(pd.DataFrame(prof),'row_profile.csv')
    json.dump(diag,open(os.path.join(OUT,'diagnostics.json'),'w'),indent=1)
    make_figure(ds,K,tab,info,diag,simdf,os.path.join(OUT,'diagnostics.png'))
    print(json.dumps({k:diag[k] for k in ('normalization','reproducibility','consistency')},indent=1))
    print('done in %.0fs'%(time.time()-t0))

def score_truth(par,ds):
    return posterior(par,ds)[3].sum()

if __name__=='__main__':
    main()
