"""Internal consistency checks on delivered per-case exports and summaries."""
import json,numpy as np,pandas as pd
r=pd.read_csv('artifacts/exports/requests.csv.gz');p=pd.read_csv('artifacts/exports/policies.csv.gz');d=pd.read_csv('artifacts/exports/diagnostics.csv.gz');c=pd.read_csv('artifacts/summaries/c1.csv');audit={}
assert len(r)==(250*2+640*3)*3*16*4
assert len(p)==(250*2+640*3)*3*16*11
assert len(d)==(250*2+640*3)*3
assert ((r.emitted+r.nonemission)==1).all()
assert (p.wrong<=p.accepted).all()
assert d.oracle_efficiency_abs.max()<1e-10
for _,row in c.iterrows():
 a=r[(r.dataset==row.dataset)&(r.model==row.model)&(r.cap==row.cap)&(r.estimator==row.estimator)&(r.replicate==4)]
 assert len(a)==row.n and int((a.signed_error+a.nonemission).sum())==row.failures
for (ds,model),g in r[(r.estimator=='permutation')&(r.replicate>=4)].groupby(['dataset','model']):
 audit[ds+'_'+model]={'requested_rows':len(g),'oracle_max_efficiency_abs':float(d[(d.dataset==ds)&(d.model==model)].oracle_efficiency_abs.max()),'boundary_ties_cases_at_P8':int(d[(d.dataset==ds)&(d.model==model)&(d.cap==8)].exact_boundary_tie.sum()),'selected_zero_cases_at_P8':int(d[(d.dataset==ds)&(d.model==model)&(d.cap==8)].exact_selected_zero.sum())}
audit['comparator_failures']={str(k):int(v) for k,v in r[r.estimator!='permutation'].groupby('estimator').nonemission.sum().items()}
with open('artifacts/summaries/audit.json','w') as f:json.dump(audit,f,indent=2)
print('All count, loss partition, efficiency, summary checks passed')
