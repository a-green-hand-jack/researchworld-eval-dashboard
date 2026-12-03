from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
for s in range(4):
    r=(P[2,s]*P[5,s]).sum()/(P[5,s]**2).sum()
    print(s,'p2~r*p5',r,np.sqrt(((P[2,s]-r*P[5,s])**2).mean()), 'q2-q5',np.sqrt(((Q[2,s]-Q[5,s])**2).mean()))
    # per-coordinate ratio via G-mass? 
    r1=np.linalg.lstsq(P[5,s],P[2,s],rcond=None)[0]
    print('  matrix fit resid',np.sqrt(((P[5,s]@r1-P[2,s])**2).mean()),np.round(np.diag(r1)[:4],3), np.round(r1[0,:4],3))
