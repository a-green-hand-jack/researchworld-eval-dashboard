import numpy as np
rng=np.random.default_rng(0)
N,r,s2=400,4,0.2
g=np.array([0.5,0.15,0.08,0.04]); g=g/g.sum()*(1-s2)
W=rng.normal(size=(N,r))*np.sqrt(g)
W[:,0]=np.sqrt(g[0])*(0.8+0.2*rng.random(N))   # positive general factor
def run(k,M=4000):
    out=[];agg=[]
    for _ in range(M):
        z=rng.normal(size=r); y=W@z+np.sqrt(s2)*rng.normal(size=N)
        idx=rng.permutation(N); S,T=idx[:k],idx[k:k+80]
        P=np.linalg.inv(np.eye(r)+W[S].T@W[S]/s2); m=P@W[S].T@y[S]/s2
        e=y[T]-W[T]@m; out.append((e**2).mean()); agg.append(e.mean()**2)
    return np.mean(out),np.mean(agg)
G=np.einsum('jm,jn->mn',W,W)/N; gm=np.diag(G)
for k in [2,4,8,16,32,64,128]:
    d=(k*gm/(s2+k*gm)).sum(); pred=s2*(1+d/k)
    e,a=run(k)
    print(k,'simulated',round(e,3),'closed form',round(pred,3),'d(k)',round(d,2),'aggregate',round(a,4))
