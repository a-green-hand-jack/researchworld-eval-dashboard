from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
Ai=np.linalg.inv(A)
cands={'I':lambda q:q,'q-sh':lambda q:q-sh,'u':lambda q:(q-sh)@A.T,'AtA(q-sh)':lambda q:((q-sh)@A.T)@A,'z=gc':lambda q:centered(q)@A,
 'AtA q':lambda q:(q@A.T)@A, 'u@A.T':lambda q:((q-sh)@A.T)@A.T,'Ginv(q-sh)':lambda q:(q-sh)@G, 'q@A':lambda q:q@A,'q-sh@A':lambda q:(q-sh)@A}
def lf2(q,p,h,n,g):
    p=p-0.5*h*g(q)
    for i in range(n):
        q=q+h*p@G; p=p-(h if i<n-1 else .5*h)*g(q)
    return q,p
for k,g in cands.items():
    q,p=lf2(q0,p0,L[0],18,g)
    print(k,np.sqrt(((q-Q[3,0])**2).mean()+((p-P[3,0])**2).mean()).round(5))
