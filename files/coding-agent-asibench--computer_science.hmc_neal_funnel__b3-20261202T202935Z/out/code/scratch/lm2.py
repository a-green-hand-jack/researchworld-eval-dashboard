from lm import *
def sk(q,p,a,kap,h):
    g=grad_potential(q);return p-a*h*grad_potential(q+kap*h*h*(g@GINV))
def v1(q,p,h,n,x):
    lam,kap=x
    for _ in range(n):
        p=p-lam*h*grad_potential(q);q=q+.5*h*p@GINV
        p=sk(q,p,1-2*lam,kap,h);q=q+.5*h*p@GINV
        p=p-lam*h*grad_potential(q)
    return q,p
def v2(q,p,h,n,x):
    lam,kap,k1,b=x
    for _ in range(n):
        p=sk(q,p,lam,k1,h);q=q+b*h*p@GINV
        p=sk(q,p,1-2*lam,kap,h);q=q+b*h*p@GINV
        p=sk(q,p,lam,k1,h)
    return q,p
def v3(q,p,h,n,x):
    b1,b2,a1,a2,k1,k2=x
    for _ in range(n):
        q=q+b1*h*p@GINV;p=sk(q,p,a1,k1,h);q=q+b2*h*p@GINV;p=sk(q,p,a2,k2,h);q=q+b2*h*p@GINV;p=sk(q,p,a1,k1,h);q=q+b1*h*p@GINV
    return q,p
for nm,fn,x0 in [('v1',v1,[0.0,0.065]),('v2',v2,[0.0,0.065,0.0,0.5]),('v3',v3,[0.0,0.5,0.0,1.0,0.0,0.065]),('v3b',v3,[0.147,0.353,-0.0068,1.0135,0.25,0.0667])]:
    try:
        x,e=lm(x0,fn,it=30);print(nm,np.round(x,5),e,flush=True)
    except Exception as ex: print(nm,'fail',ex)
