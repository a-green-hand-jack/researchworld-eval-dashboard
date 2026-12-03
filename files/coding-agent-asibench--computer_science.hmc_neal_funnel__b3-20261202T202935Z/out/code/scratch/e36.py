from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
for s in [0,2]:
    for ci in [0,5]:
        print(s,ci,'|p0|',np.linalg.norm(p0,axis=1).mean().round(3),'|pout|',np.linalg.norm(P[ci,s],axis=1).mean().round(3),'|dq|',np.linalg.norm(Q[ci,s]-q0,axis=1).mean().round(3))
    g0=gradU(q0)
    # regress p_out - p0 on g0, p0, g(q_out)
    for ci in [0,5]:
        dp=P[ci,s]-p0
        F=np.stack([g0.ravel(),p0.ravel(),gradU(Q[ci,s]).ravel(),(p0@G@A.T@A).ravel() if False else (p0@G).ravel()],1)
        w=np.linalg.lstsq(F,dp.ravel(),rcond=None)[0]
        print('  ',ci,'dp ~ [g0,p0,gout,Gp0]',np.round(w,3),'resid',np.sqrt(((F@w-dp.ravel())**2).mean()).round(4),'dp std',dp.std().round(3))
