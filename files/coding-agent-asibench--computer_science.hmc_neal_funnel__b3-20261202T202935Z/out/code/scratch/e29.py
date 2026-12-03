from e26 import *
from e7 import nm
import common
Q=b['proposal_states'];P=b['proposal_momenta']
X=[-0.00268376,0.49999371,0.64722492,0.06901562]
def err(ci,fun,x,ss=(0,1,2,3)):
    t=[]
    for s in ss:
        q,p=fun(q0,p0,L[s],x)
        t.append(np.sqrt(((q-Q[ci,s])**2).mean()+((p-P[ci,s])**2).mean()))
    return np.array(t)
# cand 0: per step scaling of p, using plain pv (FG not needed to see)
def scaled(where):
    def f(q,p,h,x):
        kap=x[0]
        q=q+0.5*h*p@G
        for i in range(18):
            g=gradU(q); p=p-h*g
            if where=='after': p=p*np.exp(kap*h)
            q=q+(h if i<17 else .5*h)*p@G
        return q,p
    return f
for w in ['after']:
    x,f=nm(lambda x:np.sqrt((err(0,scaled(w),x)**2).mean()),[0.4],it=60,sc=0.1);print('cand0 scaled',x,err(0,scaled(w),x))
