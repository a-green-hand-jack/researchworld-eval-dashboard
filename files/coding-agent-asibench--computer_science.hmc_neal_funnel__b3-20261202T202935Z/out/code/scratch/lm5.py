from lm import *
def fg_eps(q,eps,mode):
    g=grad_potential(q);d=g@GINV
    if mode=='c': hg=(grad_potential(q+eps*d)-grad_potential(q-eps*d))/(2*eps)
    else: hg=(grad_potential(q+eps*d)-g)/eps
    return g,hg
def mk(mode):
    def f(q,p,h,n,x):
        lam,b,k1,k2,leps=x;eps=np.exp(leps)
        for _ in range(n):
            g,hg=fg_eps(q,eps,mode);p=p-lam*h*(g+k1*h*h*hg)
            q=q+b*h*p@GINV
            g,hg=fg_eps(q,eps,mode);p=p-(1-2*lam)*h*(g+k2*h*h*hg)
            q=q+b*h*p@GINV
            g,hg=fg_eps(q,eps,mode);p=p-lam*h*(g+k1*h*h*hg)
        return q,p
    return f
for mode in ['c','f']:
  for le in [np.log(1e-2),np.log(1e-3)]:
    x,e=lm([-0.00269,0.5,0.6476,0.069,le],mk(mode),it=30);print(mode,np.round(x,5),'eps',np.exp(x[4]),e,flush=True)
