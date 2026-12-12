from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
X=np.c_[q0,p0,np.ones(72)]
for s in range(4):
    Y=np.c_[Q[3,s],P[3,s]]
    W=np.linalg.lstsq(X,Y,rcond=None)[0].T   # Y = W X
    Aqq=W[:12,:12];Aqp=W[:12,12:24];Apq=W[12:,:12];App=W[12:,12:24];c=W[:,24]
    print(s,L[s],'diag Aqq',np.round(np.diag(Aqq)[:4],4),'offdiag max',np.abs(Aqq-np.diag(np.diag(Aqq))).max().round(4),
      'App',np.round(np.diag(App)[:3],4),'Apq',np.round(np.diag(Apq)[:3],4),'Aqp',np.round(np.diag(Aqp)[:3],4),'c',np.round(c[:4],3))
    # eigen of Apq
    print('   Apq sym?',np.abs(Apq-Apq.T).max().round(4),' Aqq vs App',np.abs(Aqq-App.T).max().round(4))
