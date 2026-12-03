from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
P=np.load('/work/data/candidate_chain_panel.npz')
vi=b['volume_input'];vo=b['volume_output']
for c in range(6):
    X=np.c_[vi,np.ones(len(vi))]
    W,res,_,_=np.linalg.lstsq(X,vo[c],rcond=None)
    Al=W[:-1].T
    print(c,'logdet',np.linalg.slogdet(Al), 'resid',np.abs(X@W-vo[c]).max())
    s=P['panel_centered_samples'][c]
    print('  acc',P['panel_accepted'][c].mean(),'mean v',s[...,0].mean(),'var',s[...,0].var(ddof=1),'dh',np.abs(P['panel_delta_h'][c]).mean())
    print('  panel mean radius2',(s[...,1:]**2).sum(-1).mean(), 'z-ish', np.mean(np.exp(s[...,0])*(D-1)))
print(vi[:3,:4])
