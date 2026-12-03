from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
g0=np.linalg.norm(gradU(q0),axis=1)
o=np.argsort(g0)[:6]
for s in [0,2]:
  h=L[s]
  for i in o[:4]:
    free=q0[i]+18*h*(G@p0[i])
    for ci in [0,4,5]:
        dq=Q[ci,s,i]-q0[i]; 
        r=(dq*(G@p0[i])).sum()/((G@p0[i])**2).sum()/(18*h)
        rp=(P[ci,s,i]*p0[i]).sum()/(p0[i]**2).sum()
        print(s,i,round(g0[i],2),ci,'drift ratio',round(r,4),'p ratio',round(rp,4),'p perp norm',np.linalg.norm(P[ci,s,i]-rp*p0[i]).round(4),'dp',np.linalg.norm(P[ci,s,i]-p0[i]).round(4))
