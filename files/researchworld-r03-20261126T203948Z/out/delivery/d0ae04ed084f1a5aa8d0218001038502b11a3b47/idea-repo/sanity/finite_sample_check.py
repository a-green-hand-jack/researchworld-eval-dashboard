import numpy as np, sys
def fit_fa(Y,Mk,r,iters=200,rng=None):
    n,N=Y.shape
    mu=np.array([Y[Mk[:,j],j].mean() for j in range(N)])
    Yc=np.where(Mk,Y-mu,0.0)
    W=rng.normal(size=(N,r))*0.3; psi=np.full(N,0.5)
    for it in range(iters):
        Ez=np.zeros((n,r)); Ezz=np.zeros((n,r,r))
        for i in range(n):
            o=Mk[i]; Wo=W[o]; P=np.linalg.inv(np.eye(r)+(Wo.T/psi[o])@Wo)
            m=P@(Wo.T@(Yc[i,o]/psi[o])); Ez[i]=m; Ezz[i]=P+np.outer(m,m)
        Wn=np.zeros_like(W); pn=np.zeros(N)
        for j in range(N):
            o=Mk[:,j]; A=Ezz[o].sum(0)+1e-6*np.eye(r); b=(Yc[o,j,None]*Ez[o]).sum(0)
            Wn[j]=np.linalg.solve(A,b)
            res=(Yc[o,j]**2).sum()-2*Wn[j]@b+Wn[j]@A@Wn[j]
            pn[j]=max(res/o.sum(),1e-3)
        W,psi=Wn,pn
    return mu,W,psi
def post_pred(W,psi,mu,S,T,y):
    r=W.shape[1]; Ws=W[S]; P=np.linalg.inv(np.eye(r)+(Ws.T/psi[S])@Ws)
    m=P@(Ws.T@((y[S]-mu[S])/psi[S])); return mu[T]+W[T]@m
def run(M=268,N=60,r=8,dens=0.756,s2=0.16,seed=0,ks=(2,4,8,16,32,48),nt=400):
    rng=np.random.default_rng(seed)
    sh=np.array([0.6502,0.1,0.0479,0.0275,0.0214,0.0201,0.0179,0.0154]); g=sh/sh.sum()*(1-s2)
    Wt=rng.normal(size=(N,r))*np.sqrt(g)
    Wt[:,0]=np.sqrt(g[0])*(0.8+0.2*rng.random(N))
    Z=rng.normal(size=(M,r)); Y=Z@Wt.T+np.sqrt(s2)*rng.normal(size=(M,N))
    Mk=rng.random((M,N))<dens
    mu,W,psi=fit_fa(Y,Mk,r,rng=rng)
    A=psi.mean()
    Zt=rng.normal(size=(nt,r)); Yt=Zt@Wt.T+np.sqrt(s2)*rng.normal(size=(nt,N))
    T=np.arange(N-12,N); out={}
    for k in ks:
        e=[];eo=[]
        for t in range(nt):
            S=rng.permutation(N-12)[:k]
            e.append(((Yt[t,T]-post_pred(W,psi,np.zeros(N)+mu*0,S,T,Yt[t]))**2).mean())
            eo.append(((Yt[t,T]-post_pred(Wt,np.full(N,s2),np.zeros(N),S,T,Yt[t]))**2).mean())
        out[k]=(np.mean(e),np.mean(eo))
    return A,out,s2
for seed in range(3):
    A,out,s2=run(seed=seed)
    print('seed',seed,'A',round(A,3),'true s2',s2,{k:(round(a,3),round(b,3),round(a/b,2)) for k,(a,b) in out.items()})
