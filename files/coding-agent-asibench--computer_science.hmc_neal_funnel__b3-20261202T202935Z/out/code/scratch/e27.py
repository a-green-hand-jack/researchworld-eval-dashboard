from e26 import *
from e7 import nm
def obj(x,idx,ss=(0,1,2,3),full=None):
    t=0
    for s in ss:
        q,p=gen(q0[idx],p0[idx],L[s],18,*full(x))
        t+=((q-b['proposal_states'][c,s][idx])**2).mean()+((p-b['proposal_momenta'][c,s][idx])**2).mean()
    return np.sqrt(t/len(ss))
idx=np.arange(32)
fa=lambda x:(x[0],0.5,0.0,x[1])
x,f=nm(lambda x:obj(x,idx,full=fa),[-0.003,0.069],it=120,sc=0.01);print('lam,k2',x,f,obj(x,np.arange(32,72),full=fa))
fb=lambda x:(x[0],0.5,x[1],x[2])
x,f=nm(lambda x:obj(x,idx,full=fb),[-0.003,0.0,0.069],it=200,sc=0.01);print('lam,k1,k2',x,f,obj(x,np.arange(32,72),full=fb))
