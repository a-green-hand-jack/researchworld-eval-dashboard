from lr import *
def p4(X,p):
    x,yb,dd,nn=sc(X)
    E,A,a,B,bb,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2,k1,kd,l1,l2=p
    ln,ld=L(nn),L(dd)
    base=E+A*nn**-a+B*dd**-bb
    dx=x-(c0+c1*ln+c2*ld+rho*yb); dy=yb-(g0+g1*ld+g2*ln)
    kk=k*np.exp(k1*ln+kd*ld); kb=k2*np.exp(l1*ln+l2*ld)
    return base+kk*(np.exp(q*dx)-q*dx-1)/q**2+kb*(np.exp(q2*dy)-q2*dy-1)/q2**2
unp4=lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11],u[11],E_(u[12]),u[13],u[14],u[15],u[16:20]]
F['linex3']=(p4,unp4,np.array([1.8,-1,-.5,-1,-.5,-3,0,0,0,0,0,0,-3.,0.5,0,0.3,0,0,0,0]))
# base alt: E + (A N^-a + B D^-b) with joint: 1/(1/..)? use  E + A N^-a + B D^-b + C N^-a2 D^-b2
def p5(X,p):
    x,yb,dd,nn=sc(X)
    E,A,a,B,bb,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2,k1,kd,l1,l2,C,a2,b2=p
    ln,ld=L(nn),L(dd)
    base=E+A*nn**-a+B*dd**-bb+C*nn**-a2*dd**-b2
    dx=x-(c0+c1*ln+c2*ld+rho*yb); dy=yb-(g0+g1*ld+g2*ln)
    kk=k*np.exp(k1*ln+kd*ld); kb=k2*np.exp(l1*ln+l2*ld)
    return base+kk*(np.exp(q*dx)-q*dx-1)/q**2+kb*(np.exp(q2*dy)-q2*dy-1)/q2**2
F['linex4']=(p5,lambda u:np.r_[unp4(u[:20]),E_(u[20]),E_(u[21]),E_(u[22])],np.r_[F['linex3'][2],-3,-1,-1.])
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,run(nm),flush=True)
