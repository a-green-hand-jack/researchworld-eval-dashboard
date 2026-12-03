from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
c=5
def fg(q):
    g=gradU(q);d=g@G;e=1e-5
    return g,(gradU(q+e*d)-gradU(q-e*d))/(2*e)
def pvF(q,p,h,n,k):
    q=q+0.5*h*p@G
    for i in range(n):
        g,hg=fg(q); p=p-h*(g+k*h*h*hg); q=q+(h if i<n-1 else .5*h)*p@G
    return q,p
def lfF(q,p,h,n,k):
    g,hg=fg(q);p=p-0.5*h*(g+k*h*h*hg)
    for i in range(n):
        q=q+h*p@G; g,hg=fg(q); p=p-(h if i<n-1 else .5)*(g+k*h*h*hg) if False else p-(h*(g+k*h*h*hg) if i<n-1 else 0.5*h*(g+k*h*h*hg))
    return q,p
for nm,f in [('pvF',pvF),('lfF',lfF)]:
  for s in [0,1]:
    r=[]
    for k in np.linspace(-0.5,0.5,201):
        q,p=f(q0,p0,L[s],18,k)
        r.append((np.sqrt(((q-b['proposal_states'][c,s])**2).mean()+((p-b['proposal_momenta'][c,s])**2).mean()),k))
    print(nm,s,sorted(r)[:3])
