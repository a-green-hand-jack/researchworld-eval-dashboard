from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
def e(ci,s,q,p): return np.sqrt(((q-Q[ci,s])**2).mean()),np.sqrt(((p-P[ci,s])**2).mean())
def frozen(h,variant,n=18):
    g0=gradU(q0);q=q0.copy();p=p0.copy()
    if variant=='pv':
        q=q+.5*h*p@G
        for i in range(n):
            p=p-h*g0; q=q+(h if i<n-1 else .5*h)*p@G
    elif variant=='lf':
        p=p-.5*h*g0
        for i in range(n):
            q=q+h*p@G; p=p-(h if i<n-1 else .5*h)*g0
    elif variant=='se':
        for i in range(n):
            q=q+h*p@G; p=p-h*g0
    elif variant=='se2':
        for i in range(n):
            p=p-h*g0; q=q+h*p@G
    return q,p
for v in ['pv','lf','se','se2']:
    print('cand0',v,[tuple(np.round(e(0,s,*frozen(L[s],v)),5)) for s in range(4)])
def harm(h,variant,n=18):
    q=q0.copy();p=p0.copy()
    if variant=='pv':
        q=q+.5*h*p@G
        for i in range(n):
            p=p-h*q; q=q+(h if i<n-1 else .5*h)*p@G
    else:
        p=p-.5*h*q
        for i in range(n):
            q=q+h*p@G; p=p-(h if i<n-1 else .5*h)*q
    return q,p
for v in ['pv','lf']:
    print('cand3',v,[tuple(np.round(e(3,s,*harm(L[s],v)),5)) for s in range(4)])
