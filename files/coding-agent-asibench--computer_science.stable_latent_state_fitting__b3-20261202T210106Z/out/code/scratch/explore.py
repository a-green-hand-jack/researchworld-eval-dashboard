import sys; sys.path.insert(0,'/work/scratch')
import numpy as np, pandas as pd
from hmm import *
from multiprocessing import Pool
d=pd.read_csv('/work/data/sequences.csv').sort_values('global_index')
seqs=[g.sort_values('position').symbol.values for _,g in d.groupby('sequence_id')]
V=32
def job(a):
    K,r=a
    m=em(seqs,K,V,np.random.default_rng(100*K+r),iters=400)
    return K,r,m['obj'],len(m['trace'])
if __name__=='__main__':
    jobs=[(K,r) for K in range(1,11) for r in range(6)]
    with Pool(40) as p: res=p.map(job,jobs)
    for K in range(1,11):
        o=[x[2] for x in res if x[0]==K]; print(K,np.round(sorted(o),4))
