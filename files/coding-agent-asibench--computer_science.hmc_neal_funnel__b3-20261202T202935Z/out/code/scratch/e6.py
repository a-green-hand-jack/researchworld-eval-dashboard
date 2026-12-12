from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
rq=b['reverse_states'][c]-q0; rp=b['reverse_momenta'][c]+p0
print('rev rms per elem',np.sqrt((rq**2).mean((1,2))),np.sqrt((rp**2).mean((1,2))))
def errs(co,c=5):
    out=[]
    for s in range(4):
        q,p=splitting(q0,p0,L[s],18,co)
        out.append((np.sqrt(((q-b['proposal_states'][c,s])**2).mean()),np.sqrt(((p-b['proposal_momenta'][c,s])**2).mean())))
    return np.array(out)
for l in [0.6,0.61,0.62,0.63,0.65]:
    print(l,errs(omelyan_pos(l)).ravel().round(5))
print('vel .1932',errs(omelyan(0.1931833)).ravel().round(5))
