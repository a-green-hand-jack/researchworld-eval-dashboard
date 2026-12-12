import sys,numpy as np
sys.path.insert(0,'/work')
import analysis as A
prm=np.array([-0.00268917,0.49999536,0.64761835,0.06901804])
alt=np.array([-0.00268376,0.49999371,0.64722492,0.06901562])  # fit on 32 probes only
q=np.load('data/initial_latent_states.npy');m=np.load('data/transition_momenta.npy');u=np.load('data/transition_uniforms.npy')
hq=np.load('data/holdout_initial_latent_states.npy');hm=np.load('data/holdout_transition_momenta.npy');hu=np.load('data/holdout_transition_uniforms.npy')
S=A.SCH
base=A.replay(q,m,u,S['step_size'],18,prm);hb=A.replay(hq,hm,hu,S['holdout_step_size'],24,prm)
rng=np.random.default_rng(0)
for name,p2 in [('alt32',alt),('pv(0,.5,0,0)',np.array([0,.5,0,0.])),('noise1e-3',prm*(1+1e-3*rng.standard_normal(4))),('k2+3%',prm*np.array([1,1,1,1.03]))]:
    r=A.replay(q,m,u,S['step_size'],18,p2);h=A.replay(hq,hm,hu,S['holdout_step_size'],24,p2)
    print(name,'prod accept flips',(r[5]!=base[5]).sum(),'max|dq| samples',np.abs(r[1]-base[1]).max(),'holdout flips',(h[5]!=hb[5]).sum(),'holdout term max dq',np.abs(h[0]-hb[0]).max(), 'dh max diff',np.abs(r[3]-base[3]).max())
print('---')
r=A.replay(q,m,u,S['step_size'],18,alt)
d=np.abs(r[1]-base[1]).max(axis=2)  # [chain,t]
for c in range(4):
    t=np.argmax(d[c]>1e-3);print('chain',c,'first t with dq>1e-3',t,'dq there',d[c,t],'flip first',np.argmax(r[5][c]!=base[5][c]),'| dq at t=100,300,600',d[c,[100,300,600]])
# growth of difference at start
print(np.round(d[0,:20],7))
