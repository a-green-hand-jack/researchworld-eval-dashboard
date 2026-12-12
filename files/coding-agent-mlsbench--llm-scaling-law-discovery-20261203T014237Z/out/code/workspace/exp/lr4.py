from lr import *
def mkp(basef):
    def p(X,p):
        x,yb,dd,nn=sc(X)
        pb=p[:6];E,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2,k1,kd,l1,l2=p[6:]
        ln,ld=L(nn),L(dd)
        base=basef(nn,dd,ln,ld,*pb)
        dx=x-(c0+c1*ln+c2*ld+rho*yb); dy=yb-(g0+g1*ld+g2*ln)
        kk=k*np.exp(k1*ln+kd*ld); kb=k2*np.exp(l1*ln+l2*ld)
        return E+base+kk*(np.exp(q*dx)-q*dx-1)/q**2+kb*(np.exp(q2*dy)-q2*dy-1)/q2**2
    return p
rest_unp=lambda u:np.r_[u[0],E_(u[1]),u[2:7],u[7],E_(u[8]),u[9],u[10],u[11],u[12:16]]
rest0=np.array([0,-3,0,0,0,0,0,0.3,-3.,0.5,0,0.3,0,0,0,0])
rest0[0]=1.8
rest0=np.r_[1.8,-3,0,0,0,0,0,0.3,-3.,0.5,0,0.3,0,0,0,0]
def unp_gen(nb,tf):
    return lambda u:np.r_[tf(u[:nb]),rest_unp(u[nb:])]
# mult: A n^-a + B n^kk d^-b   pb=[A,a,B,b,kk,_]
def b_mult(nn,dd,ln,ld,A,a,B,b,kk,_): return A*nn**-a+B*nn**kk*dd**-b
F['mult']=(mkp(b_mult),unp_gen(6,lambda u:np.r_[E_(u[0]),E_(u[1]),E_(u[2]),E_(u[3]),u[4],0]),np.r_[-1,-.5,-1,-.5,0,0,rest0])
# chinchilla-product-ish: (A n^-a + B d^-b)^... ; alt: A n^-a + B d^-(b + kk*ln)
def b_dexp(nn,dd,ln,ld,A,a,B,b,kk,_): return A*nn**-a+B*dd**-(b+kk*ln)
F['dexp']=(mkp(b_dexp),unp_gen(6,lambda u:np.r_[E_(u[0]),E_(u[1]),E_(u[2]),E_(u[3]),u[4],0]),np.r_[-1,-.5,-1,-.5,0,0,rest0])
# both
def b_full(nn,dd,ln,ld,A,a,B,b,kk,C): return A*nn**-a+B*nn**kk*dd**-b + C*ln*ld
F['mult2']=(mkp(b_full),unp_gen(6,lambda u:np.r_[E_(u[0]),E_(u[1]),E_(u[2]),E_(u[3]),u[4],u[5]]),np.r_[-1,-.5,-1,-.5,0,0,rest0])
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,run(nm),flush=True)
