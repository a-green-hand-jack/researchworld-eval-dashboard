"""Interval-aligned denominators, unsigned verifier endpoints, comparator C2, and cost ledger.
No new SHAP calls or threshold selection. See README for raw artifact paths.
"""
import os,glob,json,pickle,time
from collections import Counter
from itertools import combinations
import numpy as np,pandas as pd
from scipy.stats import beta
from game import signed_top
from policies import membership_verifier
os.makedirs('artifacts/summaries',exist_ok=True);os.makedirs('artifacts/exports',exist_ok=True)
def cp(k,n,alpha=.05):
 if not n:return (np.nan,np.nan)
 return (0 if not k else beta.ppf(alpha/2,k,n-k+1),1 if k==n else beta.ppf(1-alpha/2,k+1,n-k))
def ci(num,den,dn,dd):
 num=np.asarray(num,float);den=np.asarray(den,float);n=len(num);idx=np.random.default_rng(np.random.SeedSequence([20261205,n])).integers(0,n,(10000,n));a=num[idx].sum(1);b=den[idx].sum(1)
 if den.sum()==0:return (np.nan,np.nan,np.nan,'undefined')
 est=num.sum()/den.sum();sparse=np.count_nonzero(num>0)<5 or np.count_nonzero(den-num>1e-15)<5 or np.any(b==0)
 if not sparse:
  q=np.quantile(a/b,[.025,.975]);sparse=q[0]==q[1]
  if not sparse:return est,float(q[0]),float(q[1]),'case-bootstrap'
 lo,hi=cp(int(np.sum(dn)),int(np.sum(dd)));return est,float(lo),float(hi),'exact-dedicated-fallback'
req=pd.read_csv('artifacts/exports/requests.csv.gz');pol=pd.read_csv('artifacts/exports/policies.csv.gz');diag=pd.read_csv('artifacts/exports/diagnostics.csv.gz');fallback=[];unsigned=[]
for keys,g in pol[pol.replicate>=4].groupby(['dataset','model','cap']):
 b=g[(g.policy=='split')&(g.replicate==4)].sort_values('case');n=len(b)
 for policy in ('contrast_matched','contrast_coverage65','margin_matched','maxse_matched','random_match'):
  a=g[(g.policy==policy)&(g.replicate==4)].sort_values('case');aonly=int(((a.accepted.to_numpy()==1)&(b.accepted.to_numpy()==0)).sum());bonly=int(((a.accepted.to_numpy()==0)&(b.accepted.to_numpy()==1)).sum())
  fallback.append(dict(dataset=keys[0],model=keys[1],cap=keys[2],quantity=policy+'_coverage_minus_split',n=n,numerator_a=aonly,numerator_b=bonly,denominator_a=n,denominator_b=n,dedicated_center=(aonly-bonly)/n))
  wa=int(a.wrong.sum());wb=int(b.wrong.sum());da=int(a.accepted.sum());db=int(b.accepted.sum());fallback.append(dict(dataset=keys[0],model=keys[1],cap=keys[2],quantity=policy+'_risk_minus_split',n=n,numerator_a=wa,numerator_b=wb,denominator_a=da,denominator_b=db,dedicated_center=wa/da-wb/db if da and db else np.nan))
 for policy,z in g.groupby('policy'):
  if policy!='verifier':continue
  z=z.sort_values(['case','replicate']);case=z.groupby('case')[['accepted','unsigned_wrong','unsigned_modal_wrong']].mean().sort_index();first=z[z.replicate==4].sort_values('case');n=len(case)
  for target,col in [('exact','unsigned_wrong'),('modal','unsigned_modal_wrong')]:
   for measure,den,dd in [('conditional',case.accepted,first.accepted),('joint',np.ones(n),np.ones(n))]:
    v=ci(case[col],den,first[col],dd);k=int(first[col].sum());N=int(np.sum(dd));row=dict(dataset=keys[0],model=keys[1],cap=keys[2],target=target,measure=measure,n_cases=n,seed4_wrong=k,seed4_denominator=N,seed4_center=k/N if N else np.nan,seed4_accepted=int(first.accepted.sum()),estimate=v[0],lo=v[1],hi=v[2],interval_method=v[3]);unsigned.append(row)
for keys,g in req[(req.estimator=='permutation')&(req.replicate==4)].groupby(['dataset','model','cap']):
 n=len(g);a=int(g.modal_error.sum());b=int(g.signed_error.sum());fallback.append(dict(dataset=keys[0],model=keys[1],cap=keys[2],quantity='modal_minus_exact',n=n,numerator_a=a,numerator_b=b,denominator_a=n,denominator_b=n,dedicated_center=(a-b)/n))
for keys,g in diag.groupby(['dataset','model','cap']):
 n=len(g);a=int(g.agreement_seed45.sum());w=int(g.wrong_agree_seed45.sum())
 for label,num,den in [('agreement',a,n),('wrong_agree',w,n),('wrong_given_agree',w,a)]:fallback.append(dict(dataset=keys[0],model=keys[1],cap=keys[2],quantity=label,n=n,numerator_a=num,numerator_b=0,denominator_a=den,denominator_b=n,dedicated_center=num/den if den else np.nan))
ss=pd.read_csv('artifacts/exports/score_scale.csv.gz');f=ss[ss.replicate==4];n=len(f);aa=int(f.prob_error.sum());bb=int(f.raw_error.sum());fallback.append(dict(dataset='acs',model='gb',cap=8,quantity='probability_minus_raw_score',n=n,numerator_a=aa,numerator_b=bb,denominator_a=n,denominator_b=n,dedicated_center=(aa-bb)/n))
pd.DataFrame(fallback).to_csv('artifacts/summaries/dedicated_centers.csv',index=False);pd.DataFrame(unsigned).to_csv('artifacts/summaries/verifier_unsigned.csv',index=False)
# All comparator C2: fixed initial votes, then disjoint eval. Pair denominator
# counts every scheduled pair, even when one or both are non-emissions.
rows=[];families={}
for name in ('german','acs'):
 for key in (('rf','gb') if name=='german' else ('rf','gb','mlp')):
  for split in ('cal','test'):
   casefiles=sorted(glob.glob(f'artifacts/cases/{name}_{key}_{split}/*.npz'));cf=sorted(glob.glob(f'artifacts/comparators/{name}_{key}_{split}/*.npz'));numseconds=0; compseconds=0
   for p in casefiles:
    with np.load(p) as z:numseconds+=float(z['seconds'])
   for p in cf:
    with np.load(p) as z:compseconds+=sum(float(np.nansum(z[k])) for k in z.files if k.endswith('_seconds'))
   families[name+'_'+key+'_'+split]={'cases':len(casefiles),'offline_cache_case_elapsed_seconds':numseconds,'comparator_calls_elapsed_seconds':compseconds}
  for p in sorted(glob.glob(f'artifacts/cases/{name}_{key}_test/*.npz')):
   n=int(os.path.basename(p)[:-4]);z=np.load(p);truth=signed_top(z['exact']);c=np.load(f'artifacts/comparators/{name}_{key}_test/{n:04}.npz')
   for P in (2,8,24):
    for method in ('kernel','leverage','wls'):
     vs=c[f'{method}_{P}_phi'];tops=[signed_top(v) if np.isfinite(v).all() else None for v in vs];votes=Counter(t for t in tops[:4] if t is not None);maxvote=max(votes.values()) if votes else 0;modes=sorted(k for k,v in votes.items() if v==maxvote);mode=modes[0] if modes else None
     pairs=list(combinations(range(4,16),2));agree=np.array([tops[i] is not None and tops[i]==tops[j] for i,j in pairs],int);wrong=np.array([tops[i] is not None and tops[i]==tops[j] and tops[i]!=truth for i,j in pairs],int);ev=[t for t in tops[4:] if t is not None];valid=bool(mode is not None and ev)
     rows.append(dict(dataset=name,model=key,case=n,cap=P,estimator=method,agreement=agree.mean(),wrong_agree=wrong.mean(),agreement_seed45=int(tops[4] is not None and tops[4]==tops[5]),wrong_seed45=int(tops[4] is not None and tops[4]==tops[5] and tops[4]!=truth),proxy_emitted=len([t for t in tops[:4] if t is not None]),eval_emitted=len(ev),mode_available=int(mode is not None),mode_tie=int(len(modes)>1),mode_wrong=int(mode!=truth) if mode is not None else np.nan,modal_error=sum(t!=mode for t in ev)/len(ev) if valid else np.nan,exact_error=sum(t!=truth for t in ev)/len(ev) if valid else np.nan,seed4_modal_error=int(tops[4]!=mode) if mode is not None and tops[4] is not None else np.nan,seed4_exact_error=int(tops[4]!=truth) if mode is not None and tops[4] is not None else np.nan))
  print(name,key,flush=True)
df=pd.DataFrame(rows);df.to_csv('artifacts/exports/comparator_c2_cases.csv.gz',index=False,compression='gzip');summary=[]
for keys,g in df.groupby(['dataset','model','cap','estimator']):
 g=g.sort_values('case');n=len(g);out=dict(zip(['dataset','model','cap','estimator'],keys));out.update(n=n,pairs_attempted=n*66,missing_proxy_cases=int((g.mode_available==0).sum()),modal_supported_cases=int(g.modal_error.notna().sum()),proxy_tie_cases=int(g.mode_tie.sum()),eval_nonemission=int((12-g.eval_emitted).sum()))
 for label,num,den,dn,dd in [('agreement',g.agreement,np.ones(n),g.agreement_seed45,np.ones(n)),('wrong_agree',g.wrong_agree,np.ones(n),g.wrong_seed45,np.ones(n)),('wrong_given_agree',g.wrong_agree,g.agreement,g.wrong_seed45,g.agreement_seed45)]:
  v=ci(num,den,dn,dd)
  for k,val in zip(('estimate','lo','hi','method'),v):out[label+'_'+k]=val
  out[label+'_seed45_numerator']=int(np.sum(dn));out[label+'_seed45_denominator']=int(np.sum(dd));out[label+'_seed45_center']=float(np.sum(dn)/np.sum(dd)) if np.sum(dd) else np.nan
 support=g[g.modal_error.notna()];out['mode_wrong_cases']=int(support.mode_wrong.sum());out['modal_minus_exact']=float((support.modal_error-support.exact_error).mean()) if len(support) else np.nan
 dedicated=g[g.seed4_modal_error.notna()];out['modal_seed4_n']=len(dedicated);out['modal_seed4_wrong']=int(dedicated.seed4_modal_error.sum());out['exact_seed4_wrong']=int(dedicated.seed4_exact_error.sum());out['modal_minus_exact_seed4']=(out['modal_seed4_wrong']-out['exact_seed4_wrong'])/len(dedicated) if len(dedicated) else np.nan
 # Signed modal-minus-exact case-bootstrap or conservative Bonferroni dedicated fallback.
 dif=(support.modal_error-support.exact_error).to_numpy();N=len(dif)
 if N:
  idx=np.random.default_rng(np.random.SeedSequence([20261205,N])).integers(0,N,(10000,N));bounds=np.quantile(dif[idx].mean(1),[.025,.975]);fallback=(np.count_nonzero(dif>0)<5 or np.count_nonzero(dif<0)<5 or bounds[0]==bounds[1])
  if fallback:
   l1,h1=cp(out['modal_seed4_wrong'],out['modal_seed4_n'],.025);l2,h2=cp(out['exact_seed4_wrong'],out['modal_seed4_n'],.025);bounds=[l1-h2,h1-l2]
  out['modal_difference_lo']=bounds[0];out['modal_difference_hi']=bounds[1];out['modal_difference_method']='exact-bonferroni-dedicated' if fallback else 'case-bootstrap'
 summary.append(out)
pd.DataFrame(summary).to_csv('artifacts/summaries/comparator_c2.csv',index=False)
with open('artifacts/summaries/run_families.json','w') as f:json.dump(families,f,indent=2)
print('additional summaries complete',flush=True)
