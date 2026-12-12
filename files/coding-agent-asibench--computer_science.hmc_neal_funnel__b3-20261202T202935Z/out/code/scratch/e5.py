from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def err(co,s=0):
    q,p=splitting(q0,p0,L[s],18,co)
    return np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean())
for nm,f in [('om',omelyan),('omp',omelyan_pos)]:
    r=sorted((err(f(l)),l) for l in np.linspace(-1,1.5,251))
    print(nm,r[:4])
# residual structure for pv
q,p=pverlet(q0,p0,L[0],18)
dq=q-b['proposal_states'][c,0];dp=p-b['proposal_momenta'][c,0]
print(np.sqrt((dq**2).mean()),np.sqrt((dp**2).mean()))
print(np.round(dq[:3],4));print(np.round(dp[:3],4))
