from integ import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
for name,f in [('leap',leap),('pv',pverlet)]:
  for s in range(4):
    best=[]
    for n in range(1,41):
        q,p=f(q0,p0,L[s],n)
        e=np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean())
        best.append((e,n))
    print(name,s,sorted(best)[:3])
