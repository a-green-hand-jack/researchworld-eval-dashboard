import sys; sys.path.insert(0,'/work/scratch')
import lib
from lib import *
b=np.load('/work/data/candidate_transition_bundle.npz')
h=b['step_size_ladder'];q0=b['probe_states'];p0=b['probe_momenta']
def cmp(fn,i,js=(0,1,2,3)):
    out=[]
    for j in js:
        q,p=fn(q0,p0,h[j])
        e=np.maximum(np.abs(q-b['proposal_states'][i,j]).max(1),np.abs(p-b['proposal_momenta'][i,j]).max(1))
        out.append(np.nanmedian(e))
    return np.array(out)
def lf(grad,L=18,Gm=G):
    def f(q,p,e):
        p=p-0.5*e*grad(q)
        for l in range(L):
            q=q+e*p@Gm
            if l<L-1: p=p-e*grad(q)
        p=p-0.5*e*grad(q)
        return q,p
    return f
