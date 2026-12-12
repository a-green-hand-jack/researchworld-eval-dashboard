import numpy as np, networkx as nx
rng=np.random.default_rng(0)
def run(G,mech,p=.5,sig=1.,R=300,feat='frac'):
    A=nx.to_scipy_sparse_array(G,format='csr').astype(float); n=A.shape[0]; d=np.asarray(A.sum(1)).ravel(); dd=np.maximum(d,1)
    def f(z):
        c=A@z; fr=c/dd
        return {'lin':1+2*z+3*fr,'cnt':1+2*z+0.5*c,'sat':1+2*z+3*(1-np.exp(-4*fr)) ,'thr':1+2*z+3*(fr>.7)}[mech]
    g=(f(np.ones(n))-f(np.zeros(n))).mean(); est=[]
    for _ in range(R):
        z=(rng.random(n)<p).astype(float); c=A@z; fr=c/dd
        y=f(z)+sig*rng.standard_normal(n)
        x=fr if feat=='frac' else c
        X=np.c_[np.ones(n),z,x]; b=np.linalg.lstsq(X,y,rcond=None)[0]
        xe1=1 if feat=='frac' else d; xe0=0 if feat=='frac' else 0*d
        est.append(b[1]+b[2]*(np.mean(xe1)-0))
    est=np.array(est); return g,est.mean()-g,est.std()
n=3000
for mech in ['lin','sat','thr']:
  for d in [5,20,80]:
    G=nx.gnp_random_graph(n,d/n,seed=1)
    print(mech,d,[round(v,3) for v in run(G,mech)])
G=nx.barabasi_albert_graph(n,10,seed=1)
for mech in ['lin','cnt','sat','thr']: print('BA',mech,[round(v,3) for v in run(G,mech)], 'cntfeat',[round(v,3) for v in run(G,mech,feat='cnt')])
