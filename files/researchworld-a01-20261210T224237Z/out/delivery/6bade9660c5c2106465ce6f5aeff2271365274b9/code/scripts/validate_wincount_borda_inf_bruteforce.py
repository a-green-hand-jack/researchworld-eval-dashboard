import sys,os,itertools; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from paths import DATA, RES
import numpy as np
from rankrules import *
rng=np.random.default_rng(11)
def wc_inf(X):  # strict-limit evaluation: p gets +1e-6 on every task
    return wincount_scores(X)
res={'wc':[0,0],'bo':[0,0]}
for trial in range(50):
    n=rng.integers(4,8); m=rng.integers(2,5); Umax=5
    S=rng.integers(0,Umax+1,(n,m)).astype(float); w=rng.integers(1,4,m).astype(float)
    for p in range(n):
        for name in ('wc','bo'):
            best=np.inf
            for dd in itertools.product(*[range(int(Umax-S[p,t])+1) for t in range(m)]):
                X=S.copy(); X[p]+=np.array(dd)+1e-6
                sc=wincount_scores(X) if name=='wc' else borda_scores(X)
                if sc[p]>np.delete(sc,p).max(): best=min(best,(w*np.array(dd)).sum())
            if name=='wc': c,_,_=solve_wincount(S,p,w,U=np.full(m,float(Umax)))
            else: c,_,_=solve_borda(S,p,w,U=np.full(m,float(Umax)))
            res[name][0]+=1
            if not (abs(c-best)<1e-9 or (np.isinf(c) and np.isinf(best))):
                res[name][1]+=1
                if res[name][1]<4: print('MISMATCH',name,trial,p,c,best)
print(res)
