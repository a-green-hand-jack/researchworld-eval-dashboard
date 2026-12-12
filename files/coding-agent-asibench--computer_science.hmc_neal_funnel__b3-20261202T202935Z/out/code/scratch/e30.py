from integ2 import *
import common
from common import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
def parts(q):
    u=(q-sh)@A.T;c=centered(q);v=c[...,0];x=c[...,1:]
    gc=np.empty_like(c)
    gc[...,0]=v/sv**2+0.5*(D-1)-0.5*np.exp(-v)*(x**2).sum(-1)
    gc[...,1:]=np.exp(-v)[...,None]*x
    gu=gc.copy(); gu[...,0]=gc[...,0]+ws*(gc[...,1:]*np.cos(u[...,:1]+ph)).sum(-1)
    return u,c,gc,gu
variants={
 'gc@A':lambda q:parts(q)[2]@A,
 'gu':lambda q:parts(q)[3],
 'gc':lambda q:parts(q)[2],
 'gu@A.T':lambda q:parts(q)[3]@A.T,
 'gc@A.T':lambda q:parts(q)[2]@A.T,
 'gu@inv':lambda q:parts(q)[3]@np.linalg.inv(A),
 'gu@invT':lambda q:parts(q)[3]@np.linalg.inv(A).T,
 'neg-cos':lambda q:(lambda u,c,gc,gu:(np.concatenate([(gc[...,:1]-ws*(gc[...,1:]*np.cos(u[...,:1]+ph)).sum(-1,keepdims=True)),gc[...,1:]],-1))@A)(*parts(q)),
 'sin':lambda q:(lambda u,c,gc,gu:(np.concatenate([(gc[...,:1]+ws*(gc[...,1:]*np.sin(u[...,:1]+ph)).sum(-1,keepdims=True)),gc[...,1:]],-1))@A)(*parts(q)),
 'trueU':common.gradU,
}
def pv2(q,p,h,n,g):
    q=q+0.5*h*p@G
    for i in range(n):
        p=p-h*g(q); q=q+(h if i<n-1 else .5*h)*p@G
    return q,p
def lf2(q,p,h,n,g,GG=G):
    p=p-0.5*h*g(q)
    for i in range(n):
        q=q+h*p@GG; p=p-(h if i<n-1 else .5*h)*g(q)
    return q,p
for ci in [3,0]:
  for nm_,g in variants.items():
    for fn,f in [('pv',pv2),('lf',lf2)]:
        q,p=f(q0,p0,L[0],18,g)
        print(ci,nm_,fn,np.sqrt(((q-Q[ci,0])**2).mean()+((p-P[ci,0])**2).mean()).round(4))
