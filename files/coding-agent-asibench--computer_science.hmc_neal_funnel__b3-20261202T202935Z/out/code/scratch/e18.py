from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
for s in [0,1,2]:
    h=L[s]
    ex=np.concatenate(pverlet(q0,p0,h/32,18*32),axis=1)
    pv=np.concatenate(pverlet(q0,p0,h,18),axis=1)
    lf=np.concatenate(leap(q0,p0,h,18),axis=1)
    ca=np.concatenate([b['proposal_states'][c,s],b['proposal_momenta'][c,s]],axis=1)
    X=np.stack([(pv-ex).ravel(),(lf-ex).ravel()],1);y=(ca-ex).ravel()
    w,res,_,_=np.linalg.lstsq(X,y,rcond=None)
    print(s,w,np.sqrt(((y-X@w)**2).mean()),np.sqrt((y**2).mean()))
