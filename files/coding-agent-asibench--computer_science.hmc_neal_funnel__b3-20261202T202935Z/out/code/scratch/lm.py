import sys,numpy as np
sys.path.insert(0,'/work')
import analysis as A
from analysis import *
b=np.load('data/candidate_transition_bundle.npz')
q0=b['probe_states'];p0=b['probe_momenta'];L=b['step_size_ladder']
Qs=b['proposal_states'][5];Ps=b['proposal_momenta'][5]
def gen7(q,p,h,n,x,fgk=True):
    b1,b2,a1,a2,k1,k2=x
    for _ in range(n):
        q=q+b1*h*p@GINV
        g,hg=fgrad(q,grad_potential);p=p-a1*h*(g+k1*h*h*hg)
        q=q+b2*h*p@GINV
        g,hg=fgrad(q,grad_potential);p=p-a2*h*(g+k2*h*h*hg)
        q=q+b2*h*p@GINV
        g,hg=fgrad(q,grad_potential);p=p-a1*h*(g+k1*h*h*hg)
        q=q+b1*h*p@GINV
    return q,p
def resid(x,fn=gen7):
    r=[]
    for s in range(4):
        q,p=fn(q0,p0,L[s],18,x)
        r+= [(q-Qs[s]).ravel(),(p-Ps[s]).ravel()]
    return np.concatenate(r)
def lm(x0,fn,it=25):
    x=np.array(x0,float);lam=1e-3
    r=resid(x,fn);f=r@r
    for k in range(it):
        J=np.empty((len(r),len(x)))
        for i in range(len(x)):
            d=1e-6*max(1,abs(x[i]));xp=x.copy();xp[i]+=d;J[:,i]=(resid(xp,fn)-r)/d
        Hm=J.T@J;gv=J.T@r
        while True:
            try: dx=-np.linalg.solve(Hm+lam*np.diag(np.diag(Hm)+1e-12),gv)
            except Exception: lam*=10;continue
            rn=resid(x+dx,fn);fn_=rn@rn
            if fn_<f: x=x+dx;r=rn;f=fn_;lam=max(lam/3,1e-9);break
            lam*=5
            if lam>1e8: return x,np.sqrt(f/len(r))
    return x,np.sqrt(f/len(r))
if __name__=='__main__':
    x0=[0,0.5,-0.00269,1.00538,0.64762,0.06902]
    print('start rms/elem',np.sqrt(np.mean(resid(x0)**2)))
    x,e=lm(x0,gen7);print('7stage LM',np.round(x,5),e)
    for s in range(4):
        r=resid(x)
        n=72*24
        print(s,np.sqrt(np.mean(r[s*2*72*12:(s+1)*2*72*12]**2)))
