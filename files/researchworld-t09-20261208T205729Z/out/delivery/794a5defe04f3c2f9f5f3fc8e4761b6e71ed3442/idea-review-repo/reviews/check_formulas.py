import numpy as np, networkx as nx
rng=np.random.default_rng(0)
n,d=4000,20
G=nx.random_regular_graph(d,n,seed=1); A=nx.to_scipy_sparse_array(G,format='csr')
def run(p,g,sig,R=300):
    out=[]
    for _ in range(R):
        z=(rng.random(n)<p).astype(float); x=A@z/d
        y=1*z+g(x)+sig*rng.standard_normal(n)
        X=np.c_[np.ones(n),z,x]; b=np.linalg.lstsq(X,y,rcond=None)[0]
        out.append(b[1]+b[2])
    out=np.array(out); return out.mean(),out.std()
for p in (.2,.5,.8):
    m,s=run(p,lambda x:x,1.0); print('lin',p,'mean',m,'sd',s,'pred sd',np.sqrt(1*(1+d)/(n*p*(1-p))))
    m,s=run(p,lambda x:x**2,0.0); print('quad(no noise) p',p,'tau true 2 est',m,'pred',1+2*p)
