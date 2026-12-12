from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
for nm,f in [('leap',leap),('pv',pverlet)]:
  for s in [0,2]:
    r=[]
    for k in np.linspace(0.97,1.03,61):
        q,p=f(q0,p0,L[s]*k,18)
        r.append((np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean()),k))
    print(nm,s,sorted(r)[:2])
