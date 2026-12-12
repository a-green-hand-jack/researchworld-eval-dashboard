import sys;sys.path.insert(0,'/workspace/exp')
from common import *
import warnings;warnings.filterwarnings('ignore')
X,y,k=load('dataconstrained')
print(k) if __name__=='__main__' else None
U,N,D=X.T
E_=np.exp;L=np.log
def fit(X,y,predf,u0s,unp,loss='soft_l1',fs=0.05,logy=True):
    best=None
    for u0 in u0s:
        f=lambda u: (L(np.clip(predf(X,unp(u)),1e-3,None))-L(y)) if logy else predf(X,unp(u))-y
        try: r=least_squares(f,u0,method='trf',max_nfev=3000,loss=loss,f_scale=fs)
        except Exception as e: continue
        if best is None or r.cost<best.cost: best=r
    return unp(best.x)
F={}
def p_mu(X,p):
    u,n,d=X.T
    E,A,a,B,b,Rd,Rn,c=p
    ud=u; rd=np.maximum(d/u-1,0)
    dp=ud+ud*Rd*(1-np.exp(-rd/Rd))
    un=np.minimum(n,c*u); rn=np.maximum(n/un-1,0)
    npar=un+un*Rn*(1-np.exp(-rn/Rn))
    return E+A*(npar/1e9)**-a+B*(dp/1e10)**-b
F['mu']=(p_mu,lambda v:np.r_[E_(v[0:5]),E_(v[5:8])],np.array([0,0,-1,0,-1,2,2,-3.]))
def p_mu0(X,p):
    u,n,d=X.T
    E,A,a,B,b,Rd=p
    rd=np.maximum(d/u-1,0)
    dp=u+u*Rd*(1-np.exp(-rd/Rd))
    return E+A*(n/1e9)**-a+B*(dp/1e10)**-b
F['mu0']=(p_mu0,lambda v:np.r_[E_(v[0:6])],np.array([0,0,-1,0,-1,2.]))
def splits():
    return {'bigN':N<2e9,'bigD':D<150e9,'bigN2':N<1.2e9, 'ND':~((N>=1e9)|(D>=150e9))}
def run(nm,seeds=6,**kw):
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(0)
    u0s=[u00+rng.normal(size=len(u00))*.5 for _ in range(seeds)]
    out=[]
    for sn,tr in splits().items():
        p=fit(X[tr],y[tr],pred,u0s,unp,**kw)
        ps=pred(X[~tr],p)
        out.append((sn,int((~tr).sum()),round(r2(y[tr],pred(X[tr],p)),4),round(r2(y[~tr],ps),4),round(np.sqrt(np.mean((y[~tr]-ps)**2)),4),round(np.mean(ps-y[~tr]),4)))
    return out
if __name__=='__main__':
    for nm in sys.argv[1:]: print(nm,*run(nm),sep='\n',flush=True)
