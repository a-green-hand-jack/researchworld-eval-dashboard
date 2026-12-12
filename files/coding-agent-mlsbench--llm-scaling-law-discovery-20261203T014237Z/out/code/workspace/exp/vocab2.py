from vocab import *
import warnings;warnings.filterwarnings('ignore')
E_=np.exp
def forms():
    F={}
    # all use scaled vars
    def sc(X): n,v,d=X.T; return n/1e9, L(v/1e4), d/1e10
    # A: tao + d offset
    def pA(X,p):
        n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,h,d0=p
        return E+A*n**-a+C*(d+d0)**-g+c*(lv-m0-m1*L(n))**2*(d+d0)**-h
    F['A']=(pA,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6],u[7],u[8],E_(u[9])],np.array([-6,0,-1,0,-1,-2,0,0,0,-4.]))
    # B: V term multiplicative on the D term: C*(d+d0)^-g * (1 + c(lv-m)^2) + additive too
    def pB(X,p):
        n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,c2,d0=p
        return E+A*n**-a+C*(d+d0)**-g*(1+c*(lv-m0-m1*L(n))**2)+c2*(lv-m0-m1*L(n))**2
    F['B']=(pB,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6],u[7],E_(u[8]),E_(u[9])],np.array([-6,0,-1,0,-1,-2,0,0,-2,-4.]))
    # C: A but V-term quadratic in lv with N dependence in curvature too, h free (no offset)
    def pC(X,p):
        n,lv,d=sc(X);E,A,a,C,g,c,m0,m1,h,d0,c1=p
        q=(lv-m0-m1*L(n))
        return E+A*n**-a+C*(d+d0)**-g+(c*q**2)*(d+d0)**-h*n**-c1
    F['C']=(pC,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6],u[7],u[8],E_(u[9]),u[10]],np.array([-6,0,-1,0,-1,-2,0,0,0,-4.,0]))
    # D: linear in lv + quadratic general: V term = c1*lv + c2*lv^2 w/ N and D interactions via exp
    def pD(X,p):
        n,lv,d=sc(X);E,A,a,C,g,d0,b1,b2,b3,b4,b5=p
        # polynomial in (lv, ln, ld) second order for the V-dependent part
        ln=L(n);ld=L(d+d0)
        return E+A*n**-a+C*(d+d0)**-g+b1*lv+b2*lv**2+b3*lv*ln+b4*lv*ld+b5*lv**2*ld
    F['D']=(pD,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11]],np.array([-6,0,-1,0,-1,-4.,0,0,0,0,0]))
    return F
if __name__=='__main__':
    F=forms()
    for nm in sys.argv[1:]:
        pred,unp,u00=F[nm]
        rng=np.random.default_rng(0)
        u0s=[u00+rng.normal(size=len(u00))*.4 for _ in range(10)]
        out=[]
        for c in (32768,48128):
            tr=X[:,1]<=c
            p,u=fit(X[tr],y[tr],pred,u0s,unp)
            out.append((round(r2(y[tr],pred(X[tr],p)),4),round(r2(y[~tr],pred(X[~tr],p)),4),round(np.sqrt(np.mean((y[~tr]-pred(X[~tr],p))**2)),4)))
        print(nm,out,flush=True)
