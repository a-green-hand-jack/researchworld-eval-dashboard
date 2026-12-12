from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
for s in [0,1]:
  h=L[s]
  for nm,f in [('leap',leap),('pv',pverlet)]:
    q,p=f(q0,p0,h,18)
    dq=(b['proposal_states'][c,s]-q);dp=(b['proposal_momenta'][c,s]-p)
    g=gradU(b['proposal_states'][c,s]);g0=gradU(q0)
    def reg(y,x):
        k=(x*y).sum()/(x*x).sum();return k,1-((y-k*x)**2).sum()/(y**2).sum()
    print(s,nm,'dp~g_final',reg(dp,g),'dp~g0',reg(dp,g0),'dq~Gp',reg(dq,p@G),'dq~Gp0',reg(dq,p0@G),'dq~dp@G',reg(dq,dp@G))
