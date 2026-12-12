from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5;s=0
t=1/(2-2**(1/3))
schemes={
'FR':[('D',t/2),('K',t),('D',(1-t)/2),('K',1-2*t),('D',(1-t)/2),('K',t),('D',t/2)],
'Yosh':[('K',t/2),('D',t),('K',(1-t)/2),('D',1-2*t),('K',(1-t)/2),('D',t),('K',t/2)],
'BM3':[('K',0.11888010966548),('D',0.29619504261126),('K',0.5-0.11888010966548),('D',1-2*0.29619504261126),('K',0.5-0.11888010966548),('D',0.29619504261126),('K',0.11888010966548)],
'McL2':[('K',0.21132486540518713),('D',0.5),('K',1-2*0.21132486540518713),('D',0.5),('K',0.21132486540518713)],
'McL2b':[('D',0.21132486540518713),('K',0.5),('D',1-2*0.21132486540518713),('K',0.5),('D',0.21132486540518713)],
'Om':omelyan(0.1931833),'Omp':omelyan_pos(0.1931833),
}
for nm,co in schemes.items():
    r=[]
    for n in range(1,61):
      for hk in [1,2,3,1/2,1/3]:
        q,p=splitting(q0,p0,L[s]*hk,n,co)
        r.append((np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean()),n,hk))
    print(nm,sorted(r)[:2])
