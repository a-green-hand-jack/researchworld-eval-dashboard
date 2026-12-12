from vocab4 import *
import vocab3
def pB2(X,p): # B with D-offset absorbed, V-optimum depends on D too
    n,lv,d=sc3(X);E,A,a,C,g,c,m0,m1,m2,c2,d0=p
    q=lv-m0-m1*L(n)-m2*L(d)
    return E+A*n**-a+C*(d+d0)**-g*(1+c*q*q)+c2*q*q
def sc3(X): n,v,d=X.T; return n/1e9, L(v/1e4), d/1e10
F['B2']=(pB2,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:9],E_(u[9]),E_(u[10])],np.array([-6,0,-1,0,-1,-2,0,0,0,-2,-4.]))
if __name__=='__main__':
    import sys
    nm=sys.argv[1]; seed=int(sys.argv[2])
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(seed)
    u0s=[u00+rng.normal(size=len(u00))*.4 for _ in range(8)]
    out=[]
    for c in (32768,48128):
        tr=X[:,1]<=c
        p,u=fit(X[tr],y[tr],pred,u0s,unp)
        out.append((round(r2(y[tr],pred(X[tr],p)),4),round(r2(y[~tr],pred(X[~tr],p)),4),round(np.sqrt(np.mean((y[~tr]-pred(X[~tr],p))**2)),4)))
    print(nm,seed,out)
