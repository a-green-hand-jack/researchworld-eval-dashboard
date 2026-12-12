import sys; sys.path.insert(0,'/work/scratch')
from integ import *; from nm import *
b=np.load('/work/data/candidate_transition_bundle.npz')
h=b['step_size_ladder'];q0=b['probe_states'];p0=b['probe_momenta']
def errs(s,j,i=5):
    q,p=run(s,q0,p0,h[j],18)
    e=np.maximum(np.abs(q-b['proposal_states'][i,j]).max(1),np.abs(p-b['proposal_momenta'][i,j]).max(1))
    return np.nan_to_num(e,nan=1e9)
def loss(s,js=(0,1,2,3)):
    return sum(np.mean(np.log(errs(s,j)+2e-5)) for j in js)
def s9(x):
    a1,a2,b1=x; a3=1-2*a1-2*a2; b2=.5-b1
    return [('d',a1),('k',b1),('d',a2),('k',b2),('d',a3),('k',b2),('d',a2),('k',b1),('d',a1)]
def s9k(x):
    a1,a2,b1=x; a3=1-2*a1-2*a2; b2=.5-b1
    return [('k',a1),('d',b1),('k',a2),('d',b2),('k',a3),('d',b2),('k',a2),('d',b1),('k',a1)]
if __name__=='__main__':
    rng=np.random.default_rng(1)
    for name,sf in [('d9',s9),('k9',s9k)]:
        for x0 in [(0.6,-0.1,0.5),(0.6,0.1,0.45),(0.3,0.1,0.2),(0.2,0.2,0.4),(0.1,0.3,0.1)]:
            x,f=nelder_mead(lambda x:loss(sf(x)),x0,0.05,400); print(name,x0,x,f,flush=True)
