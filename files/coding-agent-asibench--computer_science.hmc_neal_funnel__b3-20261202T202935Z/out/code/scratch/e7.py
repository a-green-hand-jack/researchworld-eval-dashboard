from integ2 import *
b=np.load('/work/data/candidate_transition_bundle.npz')
q0=b['probe_states'][:24];p0=b['probe_momenta'][:24];L=b['step_size_ladder']
c=5
def obj(co,ss=(0,1,2,3)):
    t=0
    for s in ss:
        q,p=splitting(q0,p0,L[s],18,co)
        t+=((q-b['proposal_states'][c,s][:24])**2).mean()+((p-b['proposal_momenta'][c,s][:24])**2).mean()
    return np.sqrt(t/len(ss))
def fam_kdkdk(x):  # K a1 D b1 K a2 D b2 K a2 D b1 K a1
    a1,b1=x; a2=0.5-a1; b2=1-2*b1
    return [('K',a1),('D',b1),('K',a2),('D',b2),('K',a2),('D',b1),('K',a1)]
def fam_dkdkd(x):
    b1,a1=x; a2=1-2*a1; b2=0.5-b1
    return [('D',b1),('K',a1),('D',b2),('K',a2),('D',b2),('K',a1),('D',b1)]
def nm(f,x0,it=150,sc=0.1):
    n=len(x0);X=[np.array(x0,float)]+[np.array(x0,float)+sc*np.eye(n)[i] for i in range(n)]
    F=[f(x) for x in X]
    for _ in range(it):
        o=np.argsort(F);X=[X[i] for i in o];F=[F[i] for i in o]
        cen=np.mean(X[:-1],0);xr=cen+(cen-X[-1]);fr=f(xr)
        if fr<F[0]:
            xe=cen+2*(cen-X[-1]);fe=f(xe)
            X[-1],F[-1]=(xe,fe) if fe<fr else (xr,fr)
        elif fr<F[-2]: X[-1],F[-1]=xr,fr
        else:
            xc=cen+0.5*(X[-1]-cen);fc=f(xc)
            if fc<F[-1]: X[-1],F[-1]=xc,fc
            else:
                X=[X[0]]+[X[0]+0.5*(x-X[0]) for x in X[1:]];F=[F[0]]+[f(x) for x in X[1:]]
    i=np.argmin(F);return X[i],F[i]
if __name__=='__main__':
    for nm_,fam,starts in [('kdkdk',fam_kdkdk,[(0.2,0.3),(0.1,0.4),(0.25,0.1),(0.4,0.1)]),('dkdkd',fam_dkdkd,[(0.2,0.3),(0.3,0.2),(0.1,0.4),(0.4,0.1)])]:
        for s0 in starts:
            x,f=nm(lambda x:obj(fam(x)),s0);print(nm_,s0,x.round(5),f)
