import numpy as np
def fb(logB_or_B, A, pi, seqs):
    pass
def forward_backward(B_obs, A, pi):
    # B_obs: T x K emission probs for sequence
    T,K=B_obs.shape
    al=np.empty((T,K)); c=np.empty(T)
    a=pi*B_obs[0]; c[0]=a.sum(); al[0]=a/c[0]
    for t in range(1,T):
        a=(al[t-1]@A)*B_obs[t]; c[t]=a.sum(); al[t]=a/c[t]
    be=np.empty((T,K)); be[-1]=1
    for t in range(T-2,-1,-1):
        be[t]=(A@(B_obs[t+1]*be[t+1]))/c[t+1]
    gam=al*be
    return al,be,c,gam
def em(seqs,K,V,rng,iters=300,tol=1e-7,init=None):
    if init is None:
        A=rng.dirichlet(np.ones(K)*2+ 3*np.eye(K)[0]*0,size=K); pi=rng.dirichlet(np.ones(K))
        B=rng.dirichlet(np.ones(V)*0.5+1,size=K)
        # data-driven init: perturb marginal
        allx=np.concatenate(seqs); m=np.bincount(allx,minlength=V)+1.; m/=m.sum()
        B=rng.dirichlet(m*V*2+0.1,size=K)
    else: A,B,pi=init
    N=sum(len(s) for s in seqs); trace=[]; prev=None
    for it in range(iters):
        An=np.zeros((K,K)); Bn=np.zeros((K,V)); pn=np.zeros(K); ll=0
        for s in seqs:
            Bo=B[:,s].T
            al,be,c,g=forward_backward(Bo,A,pi)
            ll+=np.log(c).sum()
            pn+=g[0]
            for k in range(K): Bn[k]+=np.bincount(s,weights=g[:,k],minlength=V)
            An+=A*((al[:-1]/c[1:,None]).T@(Bo[1:]*be[1:]))
        obj=-ll/N
        trace.append(obj)
        pi=pn/pn.sum()+1e-12; pi/=pi.sum()
        A=An+1e-6; A/=A.sum(1,keepdims=True)
        B=Bn+1e-6; B/=B.sum(1,keepdims=True)
        if prev is not None and abs(prev-obj)/abs(prev)<tol: break
        prev=obj
    return dict(A=A,B=B,pi=pi,obj=obj,trace=trace)
def loglik(seqs,m):
    ll=0
    for s in seqs:
        _,_,c,_=forward_backward(m['B'][:,s].T,m['A'],m['pi']); ll+=np.log(c).sum()
    return ll
