from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def imid(q,p,h,n,it=60):
    for i in range(n):
        qn,pn=q.copy(),p.copy()
        for _ in range(it):
            qm=0.5*(q+qn);pm=0.5*(p+pn)
            qn=q+h*pm@G; pn=p-h*gradU(qm)
        q,p=qn,pn
    return q,p
def avf_like(q,p,h,n):
    return q,p
def err(f,s,*a):
    q,p=f(q0,p0,L[s],*a)
    return np.sqrt(((q-b['proposal_states'][c,s])**2).mean()).round(6),np.sqrt(((p-b['proposal_momenta'][c,s])**2).mean()).round(6)
for s in range(4):
    print(s,err(imid,s,18))
