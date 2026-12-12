from lm import *
def gen7e(q,p,h,n,x):
    b1,b2,a1,a2,k1,k2,leps=x;eps=np.exp(leps)
    def K(q,p,a,k):
        g=grad_potential(q);d=g@GINV
        hg=(grad_potential(q+eps*d)-grad_potential(q-eps*d))/(2*eps)
        return p-a*h*(g+k*h*h*hg)
    for _ in range(n):
        q=q+b1*h*p@GINV;p=K(q,p,a1,k1);q=q+b2*h*p@GINV;p=K(q,p,a2,k2);q=q+b2*h*p@GINV;p=K(q,p,a1,k1);q=q+b1*h*p@GINV
    return q,p
x,e=lm([0.14723,0.35277,-0.00675,1.0135,0.25708,0.06666,np.log(1e-3)],gen7e,it=30);print(np.round(x,5),np.exp(x[6]),e)
