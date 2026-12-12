from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
Q=b['proposal_states'];P=b['proposal_momenta']
for s in [0,2]:
  for i,j in [(5,1),(5,2),(5,4),(1,4),(5,0),(5,3)]:
    print(s,i,j,np.sqrt(((Q[i,s]-Q[j,s])**2).mean()).round(5),np.sqrt(((P[i,s]-P[j,s])**2).mean()).round(5))
