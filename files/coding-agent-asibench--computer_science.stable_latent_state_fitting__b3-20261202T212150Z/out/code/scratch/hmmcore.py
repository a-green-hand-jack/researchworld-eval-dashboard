import numpy as np
EPS=1e-300
def pack(seqs):
    L=max(len(s) for s in seqs); S=len(seqs)
    X=np.zeros((S,L),int); M=np.zeros((S,L),bool)
    for i,s in enumerate(seqs): X[i,:len(s)]=s; M[i,:len(s)]=True
    return X,M
def fb(pi,A,B,X,M):
    S,L=X.shape;K=len(pi)
    E=B.T[X]  # S,L,K
    E=np.where(M[:,:,None],E,1.0)
    al=np.zeros((S,L,K));c=np.ones((S,L))
    a=pi[None]*E[:,0]; c[:,0]=a.sum(1); al[:,0]=a/c[:,0,None]
    for t in range(1,L):
        a=(al[:,t-1]@A)*E[:,t]; ct=a.sum(1)
        m=M[:,t]
        ct=np.where(m,ct,1.0); c[:,t]=ct
        al[:,t]=np.where(m[:,None],a/ct[:,None],al[:,t-1])
    be=np.ones((S,L,K))
    for t in range(L-2,-1,-1):
        m=M[:,t+1]
        b=(E[:,t+1]*be[:,t+1])@A.T/c[:,t+1,None]
        be[:,t]=np.where(m[:,None],b,1.0)
    ll=np.log(c).sum(1)
    gam=al*be
    return al,be,c,E,gam,ll
def mstep(pi,A,B,X,M,al,be,c,E,gam,alpha=1e-3):
    S,L,K=gam.shape;V=B.shape[1]
    xi=np.zeros((K,K))
    # xi_t(i,j)=al[t-1,i]*A[i,j]*E[t,j]*be[t,j]/c[t]
    w=(E[:,1:]*be[:,1:]/c[:,1:,None])*M[:,1:,None]
    xi=A*np.einsum('sti,stj->ij',al[:,:-1],w)
    g=gam*M[:,:,None]
    Bc=np.zeros((K,V))
    xm=X[M];gm=gam[M]
    for k in range(K): Bc[k]=np.bincount(xm,weights=gm[:,k],minlength=V)
    pi_n=gam[:,0].mean(0)
    return pi_n,xi,Bc
def norm(P,alpha):
    P=P+alpha; return P/P.sum(-1,keepdims=True)
def em(X,M,pi,A,B,iters=300,tol=1e-7,alpha=1e-3,trace=False):
    N=M.sum();prev=None;tr=[]
    for it in range(iters):
        al,be,c,E,gam,ll=fb(pi,A,B,X,M)
        obj=ll.sum()/N
        if trace: tr.append(obj)
        if prev is not None and abs(obj-prev)<tol*abs(prev) and it>5: break
        prev=obj
        pn,xi,Bc=mstep(pi,A,B,X,M,al,be,c,E,gam)
        pi=norm(pn,alpha);A=norm(xi,alpha);B=norm(Bc,alpha)
    al,be,c,E,gam,ll=fb(pi,A,B,X,M)
    return pi,A,B,ll.sum()/N,tr
