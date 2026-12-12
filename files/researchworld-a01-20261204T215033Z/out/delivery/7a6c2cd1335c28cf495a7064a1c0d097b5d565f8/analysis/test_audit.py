import itertools
import numpy as np
from audit import scores, cardinal, borda, replay, ranks, INF

def exhaustive(X,p,u,rule,B,strict=True):
    for k in range(X.shape[1]+1):
        for s in itertools.combinations(range(X.shape[1]),k):
            if replay(X,p,u,rule,list(s),B,strict):return k
    return INF

def test_small():
    assert ranks(np.array([9,9,6])).tolist()==[1,1,3]
    boundary=np.array(list(range(100,81,-1))+[80,80,79]); assert ranks(boundary)[19:22].tolist()==[20,20,22]
    rng=np.random.default_rng(20261204)
    for m in range(2,9):
        for iteration in range(70):
            X=rng.integers(0,11,size=(rng.integers(2,9),m)); p=int(rng.integers(len(X))); u=np.minimum(10,X[p]+rng.integers(0,11,size=m)); B=scores(X)[2]
            for rule in ('mean','median','borda'):
                for strict in (True,False):
                    k=(borda(X,p,u,B,strict)[0] if rule=='borda' else cardinal(X,p,u,rule,strict)[0]); oracle=exhaustive(X,p,u,rule,B,strict)
                    assert k==oracle,(X,p,u,rule,strict,k,oracle)
    print('490 exhaustive instances x 3 rules x 2 tie conventions passed')
if __name__=='__main__':test_small()
