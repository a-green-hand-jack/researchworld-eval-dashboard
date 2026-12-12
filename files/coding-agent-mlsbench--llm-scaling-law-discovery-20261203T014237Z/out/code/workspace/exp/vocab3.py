from vocab2 import *
import vocab2
F=vocab2.forms()
def sc(X): n,v,d=X.T; return n/1e9, L(v/1e4), d/1e10
def pG(X,p):
    n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,m2,h1,h2,d0=p
    q=lv-m0-m1*L(n)-m2*L(d+d0)
    return E+A*n**-a+C*(d+d0)**-g+c*np.exp(h1*L(n)+h2*L(d+d0))*q*q
F['G']=(pG,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11],E_(u[11])],np.array([-6,0,-1,0,-1,-2,0,0,0,0,0,-4.]))
def pH(X,p): # G without curvature scaling
    n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,m2,d0=p
    q=lv-m0-m1*L(n)-m2*L(d+d0)
    return E+A*n**-a+C*(d+d0)**-g+c*q*q
F['H']=(pH,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:9],E_(u[9])],np.array([-6,0,-1,0,-1,-2,0,0,0,-4.]))
def pI(X,p): # G with multiplicative: curvature depends on D only
    n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,m2,h2,d0=p
    q=lv-m0-m1*L(n)-m2*L(d+d0)
    return E+A*n**-a+C*(d+d0)**-g+c*np.exp(h2*L(d+d0))*q*q
F['I']=(pI,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:10],E_(u[10])],np.array([-6,0,-1,0,-1,-2,0,0,0,0,-4.]))
def evalf(nm,seeds=12,cuts=(32768,48128)):
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(0)
    u0s=[u00+rng.normal(size=len(u00))*.4 for _ in range(seeds)]
    out=[]
    for c in cuts:
        tr=X[:,1]<=c
        p,u=fit(X[tr],y[tr],pred,u0s,unp)
        out.append((round(r2(y[tr],pred(X[tr],p)),4),round(r2(y[~tr],pred(X[~tr],p)),4),round(np.sqrt(np.mean((y[~tr]-pred(X[~tr],p))**2)),4)))
    return out
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,evalf(nm),flush=True)
