"""Sufficient-condition margin/error diagnostic from frozen case exports."""
import numpy as np,pandas as pd
from scipy.stats import beta
r=pd.read_csv('artifacts/exports/requests.csv.gz');d=pd.read_csv('artifacts/exports/diagnostics.csv.gz');m=r[(r.estimator=='permutation')&(r.replicate>=4)].merge(d[['dataset','model','cap','case','reference_margin']],on=['dataset','model','cap','case'],validate='many_to_one');m['sufficient']=(m.linf<m.reference_margin).astype(int);m['wrong_sufficient']=m.signed_error*m.sufficient;m['wrong_insufficient']=m.signed_error*(1-m.sufficient)
assert m.wrong_sufficient.sum()==0
m[['dataset','model','cap','case','replicate','reference_margin','linf','signed_error','sufficient']].to_csv('artifacts/exports/margin_requests.csv.gz',index=False,compression='gzip')
def ci(num,den,dn,dd):
 num=np.asarray(num,float);den=np.asarray(den,float);n=len(num)
 if den.sum()==0:return (np.nan,np.nan,np.nan,'undefined')
 idx=np.random.default_rng(np.random.SeedSequence([20261205,n])).integers(0,n,(10000,n));a=num[idx].sum(1);b=den[idx].sum(1);estimate=num.sum()/den.sum();sparse=np.count_nonzero(num>0)<5 or np.count_nonzero(den-num>1e-15)<5 or np.any(b==0)
 if not sparse:
  q=np.quantile(a/b,[.025,.975]);sparse=q[0]==q[1]
  if not sparse:return estimate,*q,'case-bootstrap'
 k=int(np.sum(dn));N=int(np.sum(dd))
 if not N:return estimate,np.nan,np.nan,'undefined-dedicated'
 return estimate,0. if not k else beta.ppf(.025,k,N-k+1),1. if k==N else beta.ppf(.975,k+1,N-k),'exact-dedicated-fallback'
rows=[]
for keys,g in m.groupby(['dataset','model','cap']):
 case=g.groupby('case')[['sufficient','wrong_sufficient','wrong_insufficient']].mean().sort_index();first=g[g.replicate==4].sort_values('case');n=len(case);v=ci(case.sufficient,np.ones(n),first.sufficient,np.ones(n));w=ci(case.wrong_insufficient,1-case.sufficient,first.wrong_insufficient,1-first.sufficient)
 rows.append(dict(dataset=keys[0],model=keys[1],cap=keys[2],n_cases=n,attempts=len(g),sufficient_attempts=int(g.sufficient.sum()),wrong_sufficient=int(g.wrong_sufficient.sum()),sufficient_fraction=v[0],sufficient_lo=v[1],sufficient_hi=v[2],sufficient_interval=v[3],unsafe_conditional_failure=w[0],unsafe_failure_lo=w[1],unsafe_failure_hi=w[2],unsafe_interval=w[3],seed4_sufficient=int(first.sufficient.sum()),seed4_unsafe_wrong=int(first.wrong_insufficient.sum()),seed4_unsafe_total=int((1-first.sufficient).sum())))
pd.DataFrame(rows).to_csv('artifacts/summaries/margin_diagnostics.csv',index=False)
