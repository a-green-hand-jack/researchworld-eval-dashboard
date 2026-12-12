from integ2 import *
from e7 import nm
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'][:32];p0=b['probe_momenta'][:32];L=b['step_size_ladder']
c=5
def pvS(q,p,h,n,kap):
    q=q+0.5*h*p@G
    for i in range(n):
        g=gradU(q); p=p-h*gradU(q+kap*h*h*(g@G)); q=q+(h if i<n-1 else .5*h)*p@G
    return q,p
def obj(x,ss=(0,1,2,3)):
    t=0
    for s in ss:
        q,p=pvS(q0,p0,L[s],18,*x)
        t+=((q-b['proposal_states'][c,s][:32])**2).mean()+((p-b['proposal_momenta'][c,s][:32])**2).mean()
    return np.sqrt(t/len(ss))
x,f=nm(obj,[-0.06],it=80,sc=0.01);print(x,f)
x,f=nm(obj,[0.06],it=80,sc=0.01);print(x,f)
for s in range(4): print(s,obj(x,(s,)))
