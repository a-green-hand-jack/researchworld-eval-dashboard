import sys;sys.path.insert(0,'/workspace/exp')
from common import *
X,y,k=load('vocab')
def fit(X,y,predf,u0s,unp):
    best=None
    for u0 in u0s:
        f=lambda u: predf(X,unp(u))-y
        try: r=least_squares(f,u0,method='trf',max_nfev=4000)
        except Exception as e: continue
        if best is None or r.cost<best.cost: best=r
    return unp(best.x),best.x
L=np.log
def mk(name):
    if name=='human':
        def pred(X,p):
            n,v,d=X.T;E,A,a,B,b,C,g=p
            return E+A*n**-a+B*v**-b+C*d**-g
        return pred,lambda u:np.array([u[0],*np.exp(u[1:])]),[np.array([-6,0,-1,0,-1,0,-1.])],7
    if name=='quad':  # E + A N^-a + C D^-g + c (logV - m0 - m1 logN)^2
        def pred(X,p):
            n,v,d=X.T;E,A,a,C,g,c,m0,m1=p
            ln=L(n/1e9)
            return E+A*(n/1e9)**-a+C*(d/1e10)**-g+c*(L(v/1e4)-m0-m1*ln)**2
        return pred,lambda u:np.array([u[0],np.exp(u[1]),np.exp(u[2]),np.exp(u[3]),np.exp(u[4]),np.exp(u[5]),u[6],u[7]]),[np.array([-6,0,-1,0,-1,-2,0,0.])],8
    if name=='quad0':
        def pred(X,p):
            n,v,d=X.T;E,A,a,C,g,c,m0=p
            return E+A*(n/1e9)**-a+C*(d/1e10)**-g+c*(L(v/1e4)-m0)**2
        return pred,lambda u:np.array([u[0],np.exp(u[1]),np.exp(u[2]),np.exp(u[3]),np.exp(u[4]),np.exp(u[5]),u[6]]),[np.array([-6,0,-1,0,-1,-2,0.])],7
    if name=='tao':  # E + A N^-a + C D^-g + vocab term B V^-b * D^-h  (interaction)
        def pred(X,p):
            n,v,d=X.T;E,A,a,C,g,c,m0,m1,h=p
            ln=L(n/1e9)
            return E+A*(n/1e9)**-a+C*(d/1e10)**-g+c*(L(v/1e4)-m0-m1*ln)**2*(d/1e10)**-h
        return pred,lambda u:np.array([u[0],np.exp(u[1]),np.exp(u[2]),np.exp(u[3]),np.exp(u[4]),np.exp(u[5]),u[6],u[7],u[8]]),[np.array([-6,0,-1,0,-1,-2,0,0,0.])],9
def run(name,cuts=(32768,48128),seeds=8):
    pred,unp,base,k=mk(name)
    rng=np.random.default_rng(0)
    u0s=[base[0]+rng.normal(size=k)*.5 for _ in range(seeds)]
    out=[]
    for c in cuts:
        tr=X[:,1]<=c
        p,u=fit(X[tr],y[tr],pred,u0s,unp)
        out.append((r2(y[tr],pred(X[tr],p)),r2(y[~tr],pred(X[~tr],p)),np.sqrt(np.mean((y[~tr]-pred(X[~tr],p))**2))))
    return out
if __name__=='__main__':
    for n in sys.argv[1:]:
        print(n,[tuple(round(v,4) for v in o) for o in run(n)])
