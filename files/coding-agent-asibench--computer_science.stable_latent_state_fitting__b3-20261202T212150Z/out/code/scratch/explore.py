import os
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,pandas as pd,sys
from multiprocessing import Pool
from hmmcore import *
d=pd.read_csv('../data/sequences.csv').sort_values('global_index')
seqs=[g.symbol.values for _,g in d.groupby('sequence_id')]
X,M=pack(seqs)
def fit(args):
    K,seed=args
    rng=np.random.default_rng(seed)
    pi=np.ones(K)/K;A=norm(rng.random((K,K))+0.5*np.eye(K)*rng.random(),0);B=norm(rng.random((K,32))**2+.05,0)
    r=em(X,M,pi,A,B,iters=250,tol=2e-6)
    return K,seed,r[3]
if __name__=='__main__':
    jobs=[(K,s) for K in range(1,13) for s in range(6)]
    res=[]
    with Pool(40) as p:
        for r in p.imap_unordered(fit,sorted(jobs,key=lambda j:-j[0]),chunksize=1):
            res.append(r);print(r,flush=True)
    df=pd.DataFrame(res,columns=['K','seed','ll'])
    g=df.groupby('K').ll.agg(['max','mean','std']);N=M.sum()
    g['nfree']=[(k-1)+k*(k-1)+k*31 for k in g.index]
    g['bic']=-2*g['max']*N+g.nfree*np.log(N)
    print(g)
