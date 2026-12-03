from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
def asym(h,a,kscale=1.0,n=18):
    q=q0.copy();p=p0.copy()
    for i in range(n):
        q=q+a*h*p@G; p=p-kscale*h*gradU(q); q=q+(1-a)*h*p@G
    return q,p
def e(ci,s,f,*a):
    q,p=f(L[s],*a);return np.sqrt(((q-Q[ci,s])**2).mean()+((p-P[ci,s])**2).mean())
for ci in [4,1]:
  r=sorted((e(ci,0,asym,a),a) for a in np.linspace(0,1,101)); print(ci,'asym a',r[:3])
r=sorted((e(4,0,asym,.5,k),k) for k in np.linspace(0.5,1.5,101)); print('kscale',r[:3])
