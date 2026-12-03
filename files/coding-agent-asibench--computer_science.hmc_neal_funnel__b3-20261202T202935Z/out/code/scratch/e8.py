from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
for nm,f in [('leap',leap),('pv',pverlet)]:
    for s in [0,2]:
        q,p=f(q0,p0,L[s],18)
        print(nm,s,'energy rmse',np.sqrt(((H(q,p)-H(q0,p0))**2).mean()))
        for c in range(6):
            pq=b['proposal_states'][c,s];pp=b['proposal_momenta'][c,s]
            print('   cand',c,np.sqrt(((q-pq)**2).mean()).round(5),np.sqrt(((p-pp)**2).mean()).round(5))
