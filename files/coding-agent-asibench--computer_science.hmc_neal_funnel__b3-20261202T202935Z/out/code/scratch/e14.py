from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
for s in [0,2]:
  for m in [1,2,4,8,16]:
    for nm,f in [('leap',leap),('pv',pverlet)]:
        q,p=f(q0,p0,L[s]/m,18*m)
        print(s,m,nm,np.sqrt(((q-b['proposal_states'][c,s])**2).mean()).round(5),np.sqrt(((p-b['proposal_momenta'][c,s])**2).mean()).round(5))
