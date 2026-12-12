"""H1 heterogeneity check: exact n p(1-p) D'(X'X)^-1 D (column lev^2 of h1het cells with a_comm=0) vs 1+mean degree vs 1+harmonic mean degree (non-isolated), fresh graph draws. -> results/summary/h1_harmonic.txt"""
import sys; sys.path.insert(0,"code")
import numpy as np,pandas as pd,glob
from netgate.sim import *
rng=np.random.default_rng(5)
for d in (10,20,50):
  for sw in (0.0,0.5,1.0):
    c=pd.concat([pd.read_csv(f) for f in glob.glob(f"results/raw/h1het/h1het_d{d}_sw{sw}_ac0.0.csv.gz")])
    ex=(c.lev**2*c.n*.25).mean()
    ds=[];dbs=[]
    for _ in range(4):
        g=make_graph(dict(fam="dcsbm",n=4000,d=d,K=50,mix=.2,sigma_w=sw),rng); dd=g.deg[g.nz]; ds.append(1/np.mean(1/dd)); dbs.append(g.deg.mean())
    print(d,sw,"exact n*p(1-p)*lev^2",round(ex,1),"1+dbar",round(1+np.mean(dbs),1),"1+harmonic",round(1+np.mean(ds),1))
