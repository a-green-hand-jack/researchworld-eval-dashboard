"""Quota, pairing and inclusion-weight fixture for author sampler."""
import json,math,numpy as np
from vendor.leverage_sampling import CoalitionSampler
out={}
for d in (10,20):
 for p in (2,8,24):
  Q=2+2*(d-1)*p;s=CoalitionSampler(d,np.ones(d-1),random_state=42);s.sample(Q);z=s._sampled_coalitions_matrix;size=z.sum(1);counts=np.bincount(size,minlength=d+1);pool={tuple(row) for row in z};assert len(pool)==Q and all(tuple(~row) in pool for row in z)
  for k in range(1,d):
   if counts[k]:np.testing.assert_allclose(s._sampled_coalitions_probability[size==k],counts[k]/math.comb(d,k),rtol=0,atol=1e-15)
  out[f'd{d}_P{p}']={'Q':Q,'unique':len(pool),'pairs':(Q-2)//2,'quotas':counts.tolist(),'probabilities_by_size':[counts[k]/math.comb(d,k) for k in range(1,d)]}
with open('lock/leverage_weight_fixture.json','w') as f:json.dump(out,f,indent=2)
print('all quota/weight checks passed')
