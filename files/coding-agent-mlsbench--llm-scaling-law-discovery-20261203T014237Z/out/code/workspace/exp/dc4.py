from dc3 import *
import json
T=np.array([[json.loads(l)[k] for k in ['unique_tokens','params','tokens']] for l in open('/data/scaling_law/sldbench__data_constrained_scaling_law__test.jsonl')])
np.set_printoptions(precision=3,suppress=True,linewidth=200)
for nm in ['mu','s1']:
  pred,unp,u00=Fd[nm]
  rng=np.random.default_rng(0)
  u0s=[u00+rng.normal(size=len(u00))*.5 for _ in range(8)]
  for mn,mask in [('y<4.6',(D>=1e9)&(y<4.6)),('y<5.1',(D>=1e9)&(y<5.1)),('y<5.1,D>.4',(D>=4e8)&(y<5.1)),('all',D>0)]:
    p=fit(X[mask],y[mask],pred,u0s,unp)
    print(nm,mn,p)
    print('  ',pred(T,p))
