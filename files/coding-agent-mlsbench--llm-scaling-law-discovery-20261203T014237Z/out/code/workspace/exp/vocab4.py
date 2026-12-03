from vocab3 import *
import vocab3
F=vocab3.F
def sc(X): n,v,d=X.T; return n/1e9, v/1e4, d/1e10
def pJ(X,p):
    n,v,d=sc(X);E,A,a,C,g,B,b,P,pp,h,s,d0=p
    return E+A*n**-a+C*(d+d0)**-g+B*v**-b+P*v**pp*(d+d0)**-h*n**-s
F['J']=(pJ,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5:8]),E_(u[8]),u[9],u[10],E_(u[11])],np.array([-6,0,-1,0,-1,-2,-1,-2,-0.5,0,0,-4.]))
def pK(X,p): # V benefit multiplicative with D-term: C D^-g (1+ B v^-b) + penalty
    n,v,d=sc(X);E,A,a,C,g,B,b,P,pp,h,s,d0=p
    return E+A*n**-a+C*(d+d0)**-g*(1+B*v**-b)+P*v**pp*(d+d0)**-h*n**-s
F['K']=(pK,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5:8]),E_(u[8]),u[9],u[10],E_(u[11])],np.array([-6,0,-1,0,-1,-2,-1,-2,-0.5,0,0,-4.]))
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,vocab3.evalf(nm,seeds=6),flush=True)
