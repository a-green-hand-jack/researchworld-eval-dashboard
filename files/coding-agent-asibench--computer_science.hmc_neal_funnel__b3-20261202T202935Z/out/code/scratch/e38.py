from common import *
m=np.load('/work/data/transition_momenta.npy');print(m.shape,m.std(),np.cov(m.reshape(-1,12).T)[:2,:2],np.linalg.inv(G)[:2,:2])
b=np.load('/work/data/candidate_transition_bundle.npz');print(np.cov(b['probe_momenta'].T)[:2,:2])
q=np.load('/work/data/initial_latent_states.npy');print(q[:2]);print(centered(q)[:,0])
u=np.load('/work/data/transition_uniforms.npy');print(u.min(),u.max())
