"""Whole-case 95% uncertainty and prelocked decisions for exported results."""
import os,json
import numpy as np,pandas as pd
from scipy.stats import beta

root=os.environ.get('EXPORT_ROOT','artifacts/exports'); out=os.environ.get('SUMMARY_ROOT','artifacts/summaries'); req=pd.read_csv(root+'/requests.csv.gz');diag=pd.read_csv(root+'/diagnostics.csv.gz');pol=pd.read_csv(root+'/policies.csv.gz')
os.makedirs(out,exist_ok=True)
indices={}
def boots(n):
 if n not in indices:indices[n]=np.random.default_rng(np.random.SeedSequence([20261205,n])).integers(0,n,size=(10000,n))
 return indices[n]
def cp(k,n,alpha=.05):
 if not n:return (np.nan,np.nan)
 return (0. if k==0 else float(beta.ppf(alpha/2,k,n-k+1)),1. if k==n else float(beta.ppf(1-alpha/2,k+1,n-k)))
def interval(num,den=None,ded_num=None,ded_den=None):
 num=np.asarray(num,float);den=np.ones(len(num)) if den is None else np.asarray(den,float)
 total=den.sum();point=num.sum()/total if total else np.nan
 if not total:return point,np.nan,np.nan,'undefined'
 samp=boots(len(num));a=num[samp].sum(axis=1);b=den[samp].sum(axis=1)
 sparse=(np.count_nonzero(num>0)<5 or np.count_nonzero(den-num>1e-15)<5 or np.any(b==0))
 if not sparse:
  bounds=np.quantile(a/b,[.025,.975]);sparse=bounds[0]==bounds[1]
  if not sparse:return point,*map(float,bounds),'case-bootstrap'
 if ded_num is None:return point,np.nan,np.nan,'insufficient'
 lo,hi=cp(int(np.sum(ded_num)),int(np.sum(ded_den)));return point,lo,hi,'exact-dedicated-fallback'
def diff_interval(num1,den1,num2,den2,dn1,dd1,dn2,dd2,coverage=False):
 num1=np.asarray(num1,float);den1=np.asarray(den1,float);num2=np.asarray(num2,float);den2=np.asarray(den2,float)
 if den1.sum()==0 or den2.sum()==0:return (np.nan,np.nan,np.nan,'undefined')
 point=num1.sum()/den1.sum()-num2.sum()/den2.sum();idx=boots(len(num1));b1=den1[idx].sum(1);b2=den2[idx].sum(1)
 sparse=any(np.count_nonzero(x>1e-15)<5 for x in (num1,den1-num1,num2,den2-num2)) or np.any(b1==0) or np.any(b2==0)
 if coverage:
  # Dedicated-seed discordance support, independently of marginal support.
  a0=np.asarray(dn1,dtype=int);b0=np.asarray(dn2,dtype=int)
  sparse |= np.count_nonzero((a0==1)&(b0==0))<5 or np.count_nonzero((a0==0)&(b0==1))<5
 if not sparse:
  d=num1[idx].sum(1)/b1-num2[idx].sum(1)/b2;q=np.quantile(d,[.025,.975]);sparse=q[0]==q[1]
  if not sparse:return point,*map(float,q),'case-bootstrap'
 if coverage:
  a=np.asarray(dn1,dtype=int);b=np.asarray(dn2,dtype=int);plus=int(((a==1)&(b==0)).sum());minus=int(((a==0)&(b==1)).sum());lo1,hi1=cp(plus,len(a),.025);lo2,hi2=cp(minus,len(a),.025)
 else:
  if not np.sum(dd1) or not np.sum(dd2):return point,np.nan,np.nan,'undefined-dedicated'
  lo1,hi1=cp(int(np.sum(dn1)),int(np.sum(dd1)),.025);lo2,hi2=cp(int(np.sum(dn2)),int(np.sum(dd2)),.025)
 return point,lo1-hi2,hi1-lo2,'exact-bonferroni-fallback'

def spec(vals):return dict(estimate=vals[0],lo=vals[1],hi=vals[2],interval_method=vals[3])
c1=[]
for keys,g in req[req.replicate>=4].groupby(['dataset','model','cap','estimator'],sort=True):
 g=g.copy();g['failure']=g.signed_error+g.nonemission; per=g.groupby('case').failure.mean().sort_index();ded=g[g.replicate==4].sort_values('case');k=int(ded.failure.sum());n=len(ded);lo,hi=cp(k,n)
 row=dict(zip(['dataset','model','cap','estimator'],keys));row.update(n=n,failures=k,wrong=int(ded.signed_error.sum()),nonemission=int(ded.nonemission.sum()),dedicated_rate=k/n,dedicated_lo=lo,dedicated_hi=hi,decision='reliable' if hi<=.1 else 'unreliable' if lo>.1 else 'unresolved');row.update(spec(interval(per,ded_num=ded.failure,ded_den=np.ones(n))));c1.append(row)
pd.DataFrame(c1).to_csv(out+'/c1.csv',index=False)
c2=[]
for keys,g in diag.groupby(['dataset','model','cap']):
 g=g.sort_values('case');n=len(g);entry=dict(zip(['dataset','model','cap'],keys));entry['n']=n
 for label,num,den,dn,dd in [('agreement',g.agreement,np.ones(n),g.agreement_seed45,np.ones(n)),('wrong_agree',g.wrong_agree,np.ones(n),g.wrong_agree_seed45,np.ones(n)),('wrong_given_agree',g.wrong_agree,g.agreement,g.wrong_agree_seed45,g.agreement_seed45),('mode_wrong',g.mode_wrong,np.ones(n),g.mode_wrong,np.ones(n)),('mode_tie',g.mode_tie,np.ones(n),g.mode_tie,np.ones(n))]:
  v=interval(num,den,dn,dd)
  for suffix,val in zip(('estimate','lo','hi','interval_method'),v):entry[label+'_'+suffix]=val
 d=req[(req.dataset==keys[0])&(req.model==keys[1])&(req.cap==keys[2])&(req.estimator=='permutation')&(req.replicate>=4)].copy();d['difference']=d.modal_error-d.signed_error;case=d.groupby('case').difference.mean().sort_index();ded=d[d.replicate==4].sort_values('case');idx=boots(n);q=np.quantile(case.to_numpy()[idx].mean(1),[.025,.975]);entry.update(modal_minus_exact=float(case.mean()),modal_minus_exact_lo=float(q[0]),modal_minus_exact_hi=float(q[1]),modal_difference_note='case bootstrap; sparse-support check required' if (np.count_nonzero(case>0)<5 or np.count_nonzero(case<0)<5 or q[0]==q[1]) else 'case bootstrap')
 if entry['modal_difference_note']!='case bootstrap':
  lo1,hi1=cp(int(ded.modal_error.sum()),n,.025);lo2,hi2=cp(int(ded.signed_error.sum()),n,.025);entry['modal_minus_exact_lo']=lo1-hi2;entry['modal_minus_exact_hi']=hi1-lo2;entry['modal_difference_note']='exact Bonferroni marginal fallback'
 c2.append(entry)
pd.DataFrame(c2).to_csv(out+'/c2.csv',index=False)
c3=[];contrasts=[]
for keys,g0 in pol[pol.replicate>=4].groupby(['dataset','model','cap']):
 per={};ded={}
 for policy,g in g0.groupby('policy'):
  case=g.groupby('case')[['accepted','wrong','unsigned_wrong','unsigned_modal_wrong']].mean().sort_index();first=g[g.replicate==4].sort_values('case');per[policy]=case;ded[policy]=first;n=len(case)
  cov=interval(case.accepted,ded_num=first.accepted,ded_den=np.ones(n));risk=interval(case.wrong,case.accepted,first.wrong,first.accepted)
  cleft,cright=cp(int(first.accepted.sum()),n);rleft,rright=cp(int(first.wrong.sum()),int(first.accepted.sum()));row=dict(zip(['dataset','model','cap'],keys));row.update(policy=policy,n=n,ded_accepted=int(first.accepted.sum()),ded_wrong=int(first.wrong.sum()),ded_coverage=float(first.accepted.mean()),ded_coverage_lo=cleft,ded_coverage_hi=cright,ded_risk=float(first.wrong.sum()/first.accepted.sum()) if first.accepted.sum() else np.nan,ded_risk_lo=rleft,ded_risk_hi=rright,decision=('demonstrated' if cleft>=.5 and rright<=.1 else 'miss' if cright<.5 or (np.isfinite(rleft) and rleft>.1) else 'unresolved'))
  for label,v in [('coverage',cov),('risk',risk)]:
   for suffix,val in zip(('estimate','lo','hi','interval_method'),v):row[label+'_'+suffix]=val
  # Same verifier subset; unsigned mode-minus-exact conditional and joint loss.
  if policy=='verifier':
   dm=diff_interval(case.unsigned_modal_wrong,case.accepted,case.unsigned_wrong,case.accepted,first.unsigned_modal_wrong,first.accepted,first.unsigned_wrong,first.accepted)
   for suffix,val in zip(('estimate','lo','hi','interval_method'),dm):row['unsigned_mode_minus_exact_'+suffix]=val
   row['unsigned_joint_mode_minus_exact']=float((case.unsigned_modal_wrong-case.unsigned_wrong).mean())
  c3.append(row)
 for target in ('contrast_matched','contrast_coverage65','margin_matched','maxse_matched','random_match'):
  a,b=per[target],per['split'];da,db=ded[target],ded['split'];n=len(a)
  risk=diff_interval(a.wrong,a.accepted,b.wrong,b.accepted,da.wrong,da.accepted,db.wrong,db.accepted);cov=diff_interval(a.accepted,np.ones(n),b.accepted,np.ones(n),da.accepted,np.ones(n),db.accepted,np.ones(n),True)
  row=dict(zip(['dataset','model','cap'],keys));row['policy']=target
  for label,v in [('risk_difference',risk),('coverage_difference',cov)]:
   for suffix,val in zip(('estimate','lo','hi','interval_method'),v):row[label+'_'+suffix]=val
  row['comparable_coverage_superiority']=bool(risk[2]<0 and cov[1]>=-.05 and cov[2]<=.05);contrasts.append(row)
pd.DataFrame(c3).to_csv(out+'/c3.csv',index=False);pd.DataFrame(contrasts).to_csv(out+'/contrasts.csv',index=False)
print('Wrote C1/C2/C3 and paired contrasts',flush=True)
