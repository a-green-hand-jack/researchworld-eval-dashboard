from vocab import *
import warnings;warnings.filterwarnings('ignore')
runs=sorted(set(zip(X[:,0],X[:,1])))
def f1(d,p): a,b,g=p; return a+b*d**-g
def f2(d,p): a,b,g,d0=p; return a+b*(d+d0)**-g
def f3(d,p): a,b,g=p; return a-b*np.exp(-g*d)  # ?
def f4(d,p): a,b,g,h=p; return a+b*d**-g+h*d**-(2*g)
tot={}
for nm,f,p0 in [('pow',f1,[-5,1,.3]),('pow+off',f2,[-5,1,.3,0.]),('2pow',f4,[-5,1,.3,.1])]:
    se=0;cnt=0;ex=[]
    for N,V in runs:
        m=(X[:,0]==N)&(X[:,1]==V)
        d=X[m,2]/1e9;yy=y[m]
        best=None
        for g0 in [.2,.5,1.]:
            q=list(p0);q[2]=g0
            if nm=='pow+off': q[3]=0.01
            try:r=least_squares(lambda p:f(d,p)-yy,q,max_nfev=2000)
            except: continue
            if best is None or r.cost<best.cost:best=r
        se+=2*best.cost;cnt+=len(yy);ex.append(best.x)
    print(nm,np.sqrt(se/cnt))
