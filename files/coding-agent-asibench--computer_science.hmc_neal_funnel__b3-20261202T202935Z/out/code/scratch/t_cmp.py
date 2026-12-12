import sys,numpy as np,json
sys.path.insert(0,'/work')
import analysis as A
S=A.SCH
new=json.load(open('results/selected_kernel.json'))['inferred_transition']
pn=np.array([new[k] for k in ['b1','b2','a1','a2','k1','k2']])
px=[np.array([0.14723,0.35277,-0.00675,1.0135,0.25708,0.06666]),np.array([0.16215,0.33785,-0.00733,1.01467,0.23526,0.06637]),np.array([0.0,0.5,-0.00268917,1-2*-0.00268917,0.0,0.0])]
px[2]=np.array([0,0.5,0,1,0,0.069])
q=np.load('data/initial_latent_states.npy');m=np.load('data/transition_momenta.npy');u=np.load('data/transition_uniforms.npy')
hq=np.load('data/holdout_initial_latent_states.npy');hm=np.load('data/holdout_transition_momenta.npy');hu=np.load('data/holdout_transition_uniforms.npy')
base=A.replay(q,m,u,S['step_size'],18,pn);hb=A.replay(hq,hm,hu,S['holdout_step_size'],24,pn)
for i,p2 in enumerate(px):
    r=A.replay(q,m,u,S['step_size'],18,p2);h=A.replay(hq,hm,hu,S['holdout_step_size'],24,p2)
    d=np.abs(r[1]-base[1]).max(axis=2)
    print(i,'prod: first flip',[int(np.argmax(r[5][c]!=base[5][c])) for c in range(4)],'accept diff first80',(r[5][:,:80]!=base[5][:,:80]).sum(),'max dq first80',d[:,:80].max(),'max |ddh| first80',np.abs(r[3][:,:80]-base[3][:,:80]).max(),'| holdout flips',(h[5]!=hb[5]).sum(),'term dq',np.abs(h[0]-hb[0]).max(),'holdout dh max diff',np.abs(h[3]-hb[3]).max())
