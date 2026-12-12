from lr4 import *
# simplified: no curvature scaling
def p_simple(X,p):
    x,yb,dd,nn=sc(X)
    A,a,B,b,kk,E,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2=p
    ln,ld=L(nn),L(dd)
    base=E+A*nn**-a+B*nn**kk*dd**-b
    dx=x-(c0+c1*ln+c2*ld+rho*yb); dy=yb-(g0+g1*ld+g2*ln)
    return base+k*(np.exp(q*dx)-q*dx-1)/q**2+k2*(np.exp(q2*dy)-q2*dy-1)/q2**2
F['simple']=(p_simple,lambda u:np.r_[E_(u[0:4]),u[4],u[5],E_(u[6]),u[7:12],u[12],E_(u[13]),u[14],u[15],u[16]],np.array([-1,-.5,-1,-.5,0,1.8,-3,0,0,0,0,0,.3,-3,.5,0,.3]))
# cubic-in-dx asymmetry instead of linex (polynomial bowl, degree 4)
def p_poly(X,p):
    x,yb,dd,nn=sc(X)
    A,a,B,b,kk,E,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2,k1,kd,l1,l2=p
    ln,ld=L(nn),L(dd)
    base=E+A*nn**-a+B*nn**kk*dd**-b
    dx=x-(c0+c1*ln+c2*ld+rho*yb); dy=yb-(g0+g1*ld+g2*ln)
    kl=k*np.exp(k1*ln+kd*ld); kb=k2*np.exp(l1*ln+l2*ld)
    return base+kl*(dx**2+q*dx**3+q*q*dx**4*0.3)+kb*(dy**2+q2*dy**3)
F['poly']=(p_poly,lambda u:np.r_[E_(u[0:4]),u[4],u[5],E_(u[6]),u[7:12],u[12],E_(u[13]),u[14],u[15],u[16],u[17:21]],np.array([-1,-.5,-1,-.5,0,1.8,-3,0,0,0,0,0,.3,-3,.1,0,.1,0,0,0,0]))
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,run(nm),flush=True)
