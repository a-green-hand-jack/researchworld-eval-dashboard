"""Inspect per-file numeric test keys equal to main_score; equality is indicative, not definitive metadata."""
import tarfile,json, pandas as pd, numpy as np
from pathlib import Path
from experiment import load
X,names,groups,tasks=load('mteb'); src=pd.read_parquet('data/mteb_scores.parquet'); sizes=src.groupby(['model','version']).size().reset_index(name='n').sort_values(['model','n','version'],ascending=[True,False,True]); src=src.merge(sizes.drop_duplicates('model')[['model','version']],on=['model','version']); src['taskid']=src.task+'@'+src.revision; src=src[src.taskid.isin(tasks)].sort_values('path').drop_duplicates(['model','taskid']); wanted=set(src.path); rec=[]
with tarfile.open('data/mteb.tar.gz','r|gz') as f:
 for m in f:
  if m.name not in wanted: continue
  d=json.load(f.extractfile(m)); z=[s for s in d['scores']['test'] if s.get('hf_subset','default')=='default' and isinstance(s.get('main_score'),(int,float))][0]; value=z['main_score']; matches=sorted(k for k,v in z.items() if k!='main_score' and isinstance(v,(int,float)) and np.isclose(v,value,atol=1e-8,rtol=1e-7)); rec.append((m.name,d['task_name']+'@'+str(d['dataset_revision']),d.get('mteb_version',''),'|'.join(matches),'|'.join(z.get('languages') or []),str(z.get('hf_subset','default'))))
r=pd.DataFrame(rec,columns=['path','task','mteb_version','matching_numeric_keys','languages','hf_subset']); out=Path('outputs/mteb'); r.to_csv(out/'metric_audit_cases.csv',index=False); a=r.groupby(['task','matching_numeric_keys'],dropna=False).size().reset_index(name='n'); a.to_csv(out/'metric_audit_summary.csv',index=False); print('audited',len(r),'distinct task/signatures',len(a),'tasks',r.task.nunique()); print(a.to_string(index=False))
