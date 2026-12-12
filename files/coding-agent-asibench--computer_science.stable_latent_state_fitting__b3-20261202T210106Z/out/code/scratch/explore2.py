import sys,pickle; sys.path.insert(0,'/work/scratch')
import numpy as np, pandas as pd
from hmm2 import *
from multiprocessing import Pool
d=pd.read_csv('/work/data/sequences.csv').sort_values('global_index')
seqs=[g.sort_values('position').symbol.values for _,g in d.groupby('sequence_id')]
X,L,M=pad(seqs)
def job(a):
    K,r=a
    m=em(X,M,K,32,np.random.default_rng(1000*K+r),iters=2000,tol=1e-9)
    m['K']=K; m['r']=r; m['n_it']=len(m['trace']); return m
if __name__=='__main__':
    jobs=[(K,r) for K in range(10,0,-1) for r in range(20)]
    with Pool(40) as p: res=p.map(job,jobs,chunksize=1)
    pickle.dump(res,open('/work/scratch/res.pkl','wb'))
    for K in range(1,11):
        o=sorted([x['obj'] for x in res if x['K']==K]); print(K,np.round(o[:6],4),np.mean([x['n_it'] for x in res if x['K']==K]))
