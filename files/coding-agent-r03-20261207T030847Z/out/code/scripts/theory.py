"""Independent algebra checks, including a positive-definite non-submodular witness."""
from itertools import combinations
import json
from pathlib import Path
import numpy as np
from methods import choose,condition

# Independent standard normals U,V,E,W. Candidate measurements:
# X0=10U; X1=10U+V+.1E; X2=V+sqrt(.1)W. Target V.
B=np.array([[10.,0.,0.,0.],[10.,1.,.1,0.],[0.,1.,0.,np.sqrt(.1)],[0.,1.,0.,0.]])
c=B@B.T; a=np.arange(3); t=np.array([3]); assert np.linalg.eigvalsh(c).min()>0

def inv_risk(s):
    # Independent geometrical calculation: orthogonal projection in noise space.
    if not len(s): return (B[3]@B[3]).item()
    q,_=np.linalg.qr(B[list(s)].T,mode='reduced')
    return float(np.linalg.norm(B[3]-q@(q.T@B[3]))**2)

opt=min(combinations(a,2), key=inv_risk)
greedy=choose(c,a,t,2,'trace'); decisions={}
u=np.random.default_rng(84571).standard_normal((200000,4)); y=u@B.T
for s in ((),(0,),(1,), (2,), (0,1), (0,2),(1,2)):
    bb,pr=condition(c,np.array(s,dtype=int),t)
    measured=float(((y[:,t]-y[:,s]@bb)**2).mean()); risk=inv_risk(s)
    assert abs(risk-pr[0])<1e-12
    assert abs(measured/risk-1)<.012
    decisions[','.join(map(str,s)) or 'empty']=dict(risk=risk,mc_mse=measured)
assert inv_risk((0,))-inv_risk((0,1))>inv_risk(())-inv_risk((1,))
assert set(opt)!=set(greedy) and inv_risk(opt)<inv_risk(greedy)
print('analytic/QR/Monte Carlo controls passed')
Path('runs/theory.json').write_text(json.dumps(dict(draws=len(y),seed=84571,choices=decisions,greedy=greedy.tolist(),optimal=list(map(int,opt))),indent=2)+'\n')
