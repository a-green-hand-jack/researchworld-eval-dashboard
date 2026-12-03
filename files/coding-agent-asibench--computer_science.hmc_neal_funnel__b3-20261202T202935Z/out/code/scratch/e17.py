from integ2 import *
import common
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def mk(clip,mode):
    def g(q):
        g=common.gradU(q)
        if mode=='norm':
            n=np.linalg.norm(g,axis=-1,keepdims=True);return g*np.minimum(1,clip/n)
        if mode=='comp': return np.clip(g,-clip,clip)
        if mode=='tanh': return clip*np.tanh(g/clip)
    return g
import integ
def pv2(q,p,h,n,g):
    q=q+0.5*h*p@G
    for i in range(n):
        p=p-h*g(q); q=q+(h if i<n-1 else .5*h)*p@G
    return q,p
def lf2(q,p,h,n,g):
    p=p-0.5*h*g(q)
    for i in range(n):
        q=q+h*p@G; p=p-(h if i<n-1 else .5*h)*g(q)
    return q,p
for mode in ['norm','comp','tanh']:
  for nm,f in [('pv',pv2),('lf',lf2)]:
    r=[]
    for clip in np.linspace(2,40,77):
        q,p=f(q0,p0,L[0],18,mk(clip,mode))
        r.append((np.sqrt(((q-b['proposal_states'][c,0])**2).mean()+((p-b['proposal_momenta'][c,0])**2).mean()),clip))
    print(mode,nm,sorted(r)[:3])
