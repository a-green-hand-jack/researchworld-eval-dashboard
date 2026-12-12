from integ2 import *
from e19 import fg
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def gen(q,p,h,n,lam,bb,k1,k2):
    for i in range(n):
        g,hg=fg(q);p=p-lam*h*(g+k1*h*h*hg)
        q=q+bb*h*p@G
        g,hg=fg(q);p=p-(1-2*lam)*h*(g+k2*h*h*hg)
        q=q+bb*h*p@G
        g,hg=fg(q);p=p-lam*h*(g+k1*h*h*hg)
    return q,p
x=[-0.00268376,0.49999371,0.64722492,0.06901562]
for s in range(4):
    q,p=gen(q0,p0,L[s],18,*x)
    print(s,np.sqrt(((q-b['proposal_states'][c,s])[32:]**2).mean()),np.sqrt(((p-b['proposal_momenta'][c,s])[32:]**2).mean()))
