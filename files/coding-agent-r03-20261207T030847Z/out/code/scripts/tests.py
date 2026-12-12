"""Tests of prediction algebra and the realized isolation/eligibility contract."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from methods import choose,condition,moments
from run import BUDGETS,REGIMES,setup,rotations,tune,gaussian

P=Path('runs')
# In a hand-verifiable covariance, updated covariance and affine coefficient.
c=np.array([[4.,2.],[2.,9.]])
b,v=condition(c,np.array([0]),np.array([1])); assert np.allclose(b,.5) and np.allclose(v,8.)
x=np.array([[0.,0.],[1.,1.],[2.,2.],[3.,3.],[np.nan,15.]])
_,_,r,n=moments(x); assert n[0,1]==4 and np.allclose(r[0,1],1)

for ds,reg in REGIMES:
    for f in range(5):
        roster,_,(fit,dev,test),x,_=setup(ds,f)
        g=[set(roster.group.iloc[i]) for i in (fit,dev,test)]; assert not (g[0]&g[1] or g[0]&g[2] or g[1]&g[2])
        panels=rotations(x.shape[1],list(BUDGETS).index(ds),f); dest=P/f'shards/{ds}-{reg}-{f}'
        X={roster.model.iloc[i]:x[i] for i in test}
        seen=set(); ee=pd.read_csv(dest/'eligible.csv.gz').set_index(['model','rot'])
        for r in json.loads((dest/'orders.json').read_text()):
            rid=r['rot']; c,t,_=panels[rid]; a=r['available']; assert r['audit']==t.tolist()
            for m in r['models']:
                row=X[m]; assert a==c[np.isfinite(row[c])].tolist()
                i=(m,rid); assert i not in seen; seen.add(i)
                assert ee.loc[i,'targets']==int(np.isfinite(row[t]).sum()); assert ee.loc[i,'available']==len(a)
                assert ee.loc[i,'core']==(len(a)>=max(BUDGETS[ds]))
            for s in list(r['orders'].values())+r['uniform']:
                assert len(s)==min(len(a),max(BUDGETS[ds])) and len(s)==len(set(s)) and set(s)<=set(a) and not set(s)&set(t)
        expected={(m,i) for m,row in X.items() for i,(_,tt,_) in enumerate(panels) if np.isfinite(row[tt]).any()}
        assert seen==expected==set(ee.index)

# Perturb all finite audit outcomes of one test rotation; probe values unchanged.
_,_,(fit,dev,test),x,_=setup('helm',0); panels=rotations(x.shape[1],2,0); A,T,_=panels[0]
y=x.copy(); y[np.ix_(test,T)]=1-y[np.ix_(test,T)]
args=(panels,[1,4]); p=tune(x[fit],x[dev],*args); q=tune(y[fit],y[dev],*args)
assert p[-2]==q[-2] and all(np.array_equal(p[2][t],q[2][t]) for t in (20,0))
for i in test:
    a=A[np.isfinite(x[i,A])]; assert np.array_equal(x[i,a],y[i,a]); s=choose(p[2][20],a,T,4,'trace'); ss=choose(q[2][20],a,T,4,'trace'); assert np.array_equal(s,ss)
    z=gaussian(p[2][20],p[0],x[i:i+1,s],s,T)[0]; zz=gaussian(q[2][20],q[0],y[i:i+1,ss],ss,T)[0]; assert np.array_equal(z,zz)
print('OK: all archived probe orders and support, three-way disjointness, analytic fixtures, audit-label perturbation')
