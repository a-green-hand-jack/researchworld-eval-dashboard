from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
vi=b['volume_input'];vo=b['volume_output']
print(vi.shape, vi.std(0)[:3], np.abs(vi[:,:12]-q0.mean(0)).max())
X=np.c_[q0,p0,np.ones(72)]
for ci in [3,0]:
  for s in [0,2]:
    Y=np.c_[Q[ci,s],P[ci,s]]
    W=np.linalg.lstsq(X,Y,rcond=None)[0]
    print(ci,s,'affine resid',np.sqrt(((X@W-Y)**2).mean()),'Y std',Y.std())
Xv=np.c_[vi,np.ones(64)]
W=np.linalg.lstsq(Xv,vo[3],rcond=None)[0]
print(np.round(W[:-1].T[:3,:6],3));print(np.round(W[:-1].T[12:15,12:18],3))
print(np.round(W[-1],3))
