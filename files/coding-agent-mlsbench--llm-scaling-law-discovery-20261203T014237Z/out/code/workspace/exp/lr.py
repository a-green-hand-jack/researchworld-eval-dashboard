import sys;sys.path.insert(0,'/workspace/exp')
from common import *
import warnings;warnings.filterwarnings('ignore')
X,y,k=load('lrbsz')
lr,b,d,n=X.T
E_=np.exp;L=np.log
def sc(X):
    lr,b,d,n=X.T
    return L(lr/1e-3),L(b/256),d/1e11,n/1e9
def fit(X,y,predf,u0s,unp,loss='linear'):
    best=None
    for u0 in u0s:
        f=lambda u: predf(X,unp(u))-y
        try: r=least_squares(f,u0,method='trf',max_nfev=3000,loss=loss,f_scale=0.02)
        except Exception as e: continue
        if best is None or r.cost<best.cost: best=r
    return unp(best.x)
F={}
# L1: chinchilla + quadratic bowl in (x,yb) with lr* = c0+c1 ln n + c2 ln d, b*=g0+g1 ln d (+ n)
def p1(X,p):
    x,yb,dd,nn=sc(X)
    E,A,a,B,bb,k,c0,c1,c2,g0,g1,rho,k2=p
    base=E+A*nn**-a+B*dd**-bb
    dx=x-(c0+c1*L(nn)+c2*L(dd)); dy=yb-(g0+g1*L(dd))
    return base+k*dx**2+k2*dy**2+2*rho*dx*dy
F['quad']=(p1,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11],u[11],E_(u[12])],np.array([1.8,-1,-.5,-1,-.5,-3,0,0,0,0,0,0,-3.]))
# L2: linex asymmetric in dx
def p2(X,p):
    x,yb,dd,nn=sc(X)
    E,A,a,B,bb,k,c0,c1,c2,g0,g1,rho,k2,q=p
    base=E+A*nn**-a+B*dd**-bb
    dx=x-(c0+c1*L(nn)+c2*L(dd)+rho*yb); dy=yb-(g0+g1*L(dd))
    return base+k*(np.exp(q*dx)-q*dx-1)/q**2+k2*dy**2
F['linex']=(p2,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11],u[11],E_(u[12]),u[13]],np.array([1.8,-1,-.5,-1,-.5,-3,0,0,0,0,0,0.3,-3.,0.5]))
# L3: linex + bsz also depends on n
def p3(X,p):
    x,yb,dd,nn=sc(X)
    E,A,a,B,bb,k,c0,c1,c2,g0,g1,rho,k2,q,g2,q2=p
    base=E+A*nn**-a+B*dd**-bb
    dx=x-(c0+c1*L(nn)+c2*L(dd)+rho*yb); dy=yb-(g0+g1*L(dd)+g2*L(nn))
    return base+k*(np.exp(q*dx)-q*dx-1)/q**2+k2*(np.exp(q2*dy)-q2*dy-1)/q2**2
F['linex2']=(p3,lambda u:np.r_[u[0],E_(u[1:5]),E_(u[5]),u[6:11],u[11],E_(u[12]),u[13],u[14],u[15]],np.array([1.8,-1,-.5,-1,-.5,-3,0,0,0,0,0,0.3,-3.,0.5,0,0.3]))
def splits():
    S={}
    S['N1B']=(~((n==1073741824.)&(d>=20e9)))
    S['D100']=(d<100e9)
    S['big']=(n*d<4e19)
    return S
def run(nm,seeds=4,loss='linear'):
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(0)
    u0s=[u00+rng.normal(size=len(u00))*.3 for _ in range(seeds)]
    out=[]
    for sn,tr in splits().items():
        p=fit(X[tr],y[tr],pred,u0s,unp,loss)
        ps=pred(X[~tr],p)
        out.append((sn,round(r2(y[tr],pred(X[tr],p)),4),round(r2(y[~tr],ps),4),round(np.sqrt(np.mean((y[~tr]-ps)**2)),4),round(np.mean(ps-y[~tr]),4)))
    return out
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,run(nm),flush=True)
