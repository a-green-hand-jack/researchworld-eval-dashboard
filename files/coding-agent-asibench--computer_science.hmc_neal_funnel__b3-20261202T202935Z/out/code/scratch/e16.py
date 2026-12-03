from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5;s=0
q,p=pverlet(q0,p0,L[s],18)
e=np.linalg.norm(p-b['proposal_momenta'][c,s],axis=1);eq=np.linalg.norm(q-b['proposal_states'][c,s],axis=1)
v=centered(q0)[:,0]
o=np.argsort(e)
print(np.round(e[o],4));print(np.round(v[o],2));print(np.round(eq[o],4))
print(np.round(np.linalg.norm(gradU(q0),axis=1)[o],1))
