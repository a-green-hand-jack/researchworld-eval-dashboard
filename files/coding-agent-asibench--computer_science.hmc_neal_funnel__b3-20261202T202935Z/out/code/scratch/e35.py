from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Q=b['proposal_states'];P=b['proposal_momenta']
def run(h,beta,place,mode='exp',n=18):
    f=np.exp(beta*h) if mode=='exp' else (1+beta*h)
    q=q0+0.5*h*p0@G;p=p0.copy()
    for i in range(n):
        if place=='pre': p=p*f
        p=p-h*gradU(q)
        if place=='post': p=p*f
        q=q+(h if i<n-1 else .5*h)*p@G
        if place=='drift': p=p*f
    if place=='end': p=p*f**n
    return q,p
for place in ['pre','post','drift','end']:
    r=[]
    for beta in np.linspace(-1,1.5,101):
        q,p=run(L[0],beta,place)
        r.append((np.sqrt(((q-Q[0,0])**2).mean()+((p-P[0,0])**2).mean()),beta))
    print(place,sorted(r)[:2])
