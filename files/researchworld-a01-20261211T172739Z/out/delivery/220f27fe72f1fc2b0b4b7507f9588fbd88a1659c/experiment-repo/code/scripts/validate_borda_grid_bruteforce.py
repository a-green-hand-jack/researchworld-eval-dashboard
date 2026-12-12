import sys,os,itertools; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from paths import DATA, RES
import numpy as np
from rankrules import *
rng=np.random.default_rng(5)
bad=0; tot=0
for trial in range(60):
    n=rng.integers(4,8); m=rng.integers(2,5); Umax=5
    S=rng.integers(0,Umax+1,(n,m)).astype(float); w=rng.integers(1,4,m).astype(float)
    for p in range(n):
        best=np.inf
        for dd in itertools.product(*[range(int(Umax-S[p,t])+1) for t in range(m)]):
            X=S.copy(); X[p]+=dd; Bx=borda_scores(X)
            if Bx[p]>np.delete(Bx,p).max(): best=min(best,(w*np.array(dd)).sum())
        c,dl,info=solve_borda(S,p,w,U=np.full(m,float(Umax)),eps=np.ones(m))
        tot+=1
        if not (abs(c-best)<1e-9 or (np.isinf(c) and np.isinf(best))):
            bad+=1
            if bad<6: print('MISMATCH',trial,p,c,best,info)
print(tot,'cases, mismatches',bad)
