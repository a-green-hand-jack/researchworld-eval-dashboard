from integ2 import *
from e7 import nm
from e19 import fg
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'][:32];p0=b['probe_momenta'][:32];L=b['step_size_ladder']
c=5
def om_fg(q,p,h,n,lam,k):
    for i in range(n):
        g=gradU(q);p=p-lam*h*g
        q=q+0.5*h*p@G
        g,hg=fg(q);p=p-(1-2*lam)*h*(g+k*h*h*hg)
        q=q+0.5*h*p@G
        g=gradU(q);p=p-lam*h*g
    return q,p
def obj(x,ss=(0,1,2,3)):
    t=0
    for s in ss:
        q,p=om_fg(q0,p0,L[s],18,*x)
        t+=((q-b['proposal_states'][c,s][:32])**2).mean()+((p-b['proposal_momenta'][c,s][:32])**2).mean()
    return np.sqrt(t/len(ss))
if __name__=='__main__':
  for st in [(0.0,0.065),(0.1666,0.04),(0.2,0.1),(0.1,0.05)]:
    x,f=nm(obj,st,it=150,sc=0.03);print(st,x,f)
