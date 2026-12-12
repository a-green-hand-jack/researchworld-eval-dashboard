from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def err(co,s=0):
    q,p=splitting(q0,p0,L[s],18,co)
    return np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean())
for nm,f in [('om',omelyan),('omp',omelyan_pos)]:
    r=[(err(f(l)),l) for l in np.linspace(0,0.5,51)]
    print(nm,sorted(r)[:3])
# Forest-Ruth, yoshida
th=1/(2-2**(1/3))
fr=[('D',th/2),('K',th),('D',(1-th)/2),('K',1-2*th),('D',(1-th)/2),('K',th),('D',th/2)]
print('FR',err(fr))
w1=1/(2-2**(1/3));w0=1-2*w1
yo=[('K',w1/2),('D',w1),('K',(w0+w1)/2),('D',w0),('K',(w0+w1)/2),('D',w1),('K',w1/2)]
print('yosh',err(yo))
