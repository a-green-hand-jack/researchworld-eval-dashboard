import sys,time; sys.path.insert(0,'/work/scratch')
import numpy as np, pandas as pd
from hmm2 import *
d=pd.read_csv('/work/data/sequences.csv').sort_values('global_index')
seqs=[g.sort_values('position').symbol.values for _,g in d.groupby('sequence_id')]
X,L,M=pad(seqs)
t=time.time(); m=em(X,M,6,32,np.random.default_rng(1),iters=50); print(time.time()-t,m['obj'],m['trace'][:3])
