"""Descriptive cost, tolerances, risk-coverage curves and score-scale audit."""
import json,os
import numpy as np,pandas as pd
from scipy.stats import beta
os.makedirs('artifacts/summaries',exist_ok=True)
r=pd.read_csv('artifacts/exports/requests.csv.gz');d=pd.read_csv('artifacts/exports/diagnostics.csv.gz');lat=pd.read_csv('artifacts/exports/latency.csv.gz');ss=pd.read_csv('artifacts/exports/score_scale.csv.gz');
lat.loc[lat.predictor_rows<0,'predictor_rows']=np.nan
lat.loc[lat.unique_masks<0,'unique_masks']=np.nan
with open('lock/pilot.json') as f:pilot=json.load(f)
with open('lock/pilot_extra.json') as f:extra=json.load(f)
table=[]
for keys,g in r[(r.estimator=='permutation')&(r.replicate>=4)].groupby(['dataset','model','cap']):
 v=dict(zip(['dataset','model','cap'],keys));v.update(signed_error=g.signed_error.mean(),unsigned_error=g.unsigned_error.mean(),tolerant_1pct=g.tolerant_error_1pct.mean(),tolerant_5pct=g.tolerant_error_5pct.mean(),mean_linf=g.linf.mean(),median_linf=g.linf.median(),seed_case_attempts=len(g));table.append(v)
pd.DataFrame(table).to_csv('artifacts/summaries/tolerance.csv',index=False)
curves=[]
for keys,g in r[(r.estimator=='permutation')&(r.replicate>=4)].groupby(['dataset','model','cap']):
 for metric in ('margin','maxse','contrast'):
  vals=g[metric].to_numpy();err=g.signed_error.to_numpy()
  for target in np.linspace(0,1,21):
   threshold=float(np.quantile(vals,1-target));accept=vals>=threshold if target else np.zeros(len(vals),bool)
   curves.append(dict(zip(['dataset','model','cap'],keys),metric=metric,coverage=accept.mean(),risk=err[accept].mean() if accept.any() else np.nan,threshold=threshold,accepted=int(accept.sum()),attempts=len(err),interpretation='descriptive test threshold; not locked policy'))
pd.DataFrame(curves).to_csv('artifacts/summaries/curves.csv',index=False)
cost=[]
for keys,g in lat.groupby(['dataset','model','method','cap']):
 row=dict(zip(['dataset','model','method','cap'],keys));row.update(n=len(g),p50_seconds=g.seconds.quantile(.5),p95_seconds=g.seconds.quantile(.95),p50_rows=g.predictor_rows.median(),p95_rows=g.predictor_rows.quantile(.95),p50_unique_masks=g.unique_masks.median(),p50_setup_seconds=g.setup_seconds.median(),failures=int(g.error.notna().sum()))
 if row['method']!='exact_access':
  cell=keys[0]+'_'+keys[1];tier=pilot['cells'][cell]['latency_tier_ms'];method=keys[2];row['pilot_tier_ms']=tier
  if method in ('permutation','kernel','leverage','wls'):
   timings=extra['cells'][cell]['timing'];valid=[P for P in (2,8,24) if 1000*np.quantile(timings[method+'_'+str(P)],.95)<=tier];row['locked_tier_cap']=max(valid) if valid else np.nan
 cost.append(row)
pd.DataFrame(cost).to_csv('artifacts/summaries/cost.csv',index=False)
case=ss.groupby('case')[['raw_error','prob_error','exact_game_changed']].mean();rng=np.random.default_rng(20261205);idx=rng.integers(0,len(case),size=(10000,len(case)));dif=(case.prob_error-case.raw_error).to_numpy();q=np.quantile(dif[idx].mean(1),[.025,.975]);method='case bootstrap; descriptive paired score-game contrast'
if min(np.count_nonzero(dif>0),np.count_nonzero(dif<0))<5 or q[0]==q[1]:
 first=ss[ss.replicate==4];n=len(first)
 def cp(k): return (0. if k==0 else float(beta.ppf(.0125,k,n-k+1)),1. if k==n else float(beta.ppf(.9875,k+1,n-k)))
 a=cp(int(first.prob_error.sum()));b=cp(int(first.raw_error.sum()));q=np.array([a[0]-b[1],a[1]-b[0]]);method='Bonferroni marginal exact fallback, dedicated replicate'
with open('artifacts/summaries/score_scale.json','w') as f:json.dump({'cases':len(case),'raw_seed_average_error':float(case.raw_error.mean()),'prob_seed_average_error':float(case.prob_error.mean()),'paired_difference_probability_minus_raw':float(dif.mean()),'paired_difference_ci':q.tolist(),'exact_signed_set_change_fraction':float(case.exact_game_changed.mean()),'interval':method},f,indent=2)
print('supplement summaries complete',flush=True)
