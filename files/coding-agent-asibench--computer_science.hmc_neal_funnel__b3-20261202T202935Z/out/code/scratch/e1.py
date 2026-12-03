from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder'];print(L,S['step_size'])
# grad check
e=1e-6;i=3
qq=q0[0].copy();qp=qq.copy();qp[i]+=e;qm=qq.copy();qm[i]-=e
print((U(qp)-U(qm))/2/e,gradU(qq)[i])
print(np.abs(q0).max(),np.abs(p0).std())
for c in range(6):
  for s in range(4):
    qp=b['proposal_states'][c,s];pp=b['proposal_momenta'][c,s]
    dh=H(qp,pp)-H(q0,p0)
    rs=b['reverse_states'][c,s]-q0; rm=b['reverse_momenta'][c,s]+p0
    print(c,s,np.sqrt((dh**2).mean()),np.percentile(np.linalg.norm(rs,axis=1)+np.linalg.norm(rm,axis=1),95))
