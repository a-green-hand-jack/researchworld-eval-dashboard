import numpy as np
def pad(seqs):
    S=len(seqs); T=max(len(s) for s in seqs)
    X=np.zeros((S,T),int); L=np.array([len(s) for s in seqs])
    for i,s in enumerate(seqs): X[i,:len(s)]=s
    M=np.arange(T)[None,:]<L[:,None]
    return X,L,M
def fbb(X,M,A,B,pi):
    S,T=X.shape; K=len(pi)
    E=B[:,X].transpose(1,2,0)  # S,T,K
    E=np.where(M[:,:,None],E,1.0)
    al=np.empty((S,T,K)); c=np.ones((S,T))
    a=pi[None]*E[:,0]; c[:,0]=a.sum(1); al[:,0]=a/c[:,0:1]
    for t in range(1,T):
        a=(al[:,t-1]@A)*E[:,t]; ct=a.sum(1); 
        m=M[:,t]
        ct=np.where(m,ct,1.0); c[:,t]=ct; al[:,t]=np.where(m[:,None],a/ct[:,None],al[:,t-1])
    be=np.ones((S,T,K))
    for t in range(T-2,-1,-1):
        v=((E[:,t+1]*be[:,t+1])@A.T)/c[:,t+1:t+2]
        be[:,t]=np.where(M[:,t+1][:,None],v,1.0)
    gam=al*be*M[:,:,None]
    return E,al,be,c,gam
def estep(X,M,A,B,pi):
    E,al,be,c,gam=fbb(X,M,A,B,pi)
    ll=np.log(c).sum()
    S,T,K=gam.shape
    # xi sum over t of al[t,i]*A[i,j]*E[t+1,j]*be[t+1,j]/c[t+1]
    w=(E[:,1:]*be[:,1:]/c[:,1:,None])*M[:,1:,None]
    An=A*np.einsum('sti,stj->ij',al[:,:-1],w)
    return ll,gam,An
def mstep(X,gam,An,V,smooth=1e-6):
    K=gam.shape[2]
    Bn=np.zeros((K,V))
    for k in range(K): Bn[k]=np.bincount(X.ravel(),weights=gam[:,:,k].ravel(),minlength=V)
    pn=gam[:,0].sum(0)
    return Bn,pn
def em(X,M,K,V,rng,iters=300,tol=1e-8,init=None):
    N=M.sum()
    if init is None:
        A=rng.dirichlet(np.ones(K)*1.0+2*np.eye(K)[0]*0,size=K); pi=rng.dirichlet(np.ones(K))
        allx=X[M]; m=np.bincount(allx,minlength=V)+1.; m/=m.sum()
        B=rng.dirichlet(m*V*1.5+0.1,size=K)
    else: A,B,pi=[x.copy() for x in init]
    trace=[]; prev=None
    for it in range(iters):
        ll,gam,An=estep(X,M,A,B,pi)
        obj=-ll/N; trace.append(obj)
        Bn,pn=mstep(X,gam,An,V)
        pi=(pn+1e-6)/(pn+1e-6).sum()
        A=An+1e-6; A/=A.sum(1,keepdims=True)
        B=Bn+1e-6; B/=B.sum(1,keepdims=True)
        if prev is not None and abs(prev-obj)/abs(prev)<tol: break
        prev=obj
    return dict(A=A,B=B,pi=pi,obj=obj,trace=np.array(trace))
