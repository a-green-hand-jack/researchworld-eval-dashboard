"""Stream fixed MTEB snapshot; retain test/default single main scores, exact dataset revision."""
import tarfile,json,math,collections, pandas as pd
rows=[]; rejected=[]; counts=collections.Counter()
with tarfile.open('data/mteb.tar.gz','r|gz') as f:
 for member in f:
  if not member.isfile() or '/results/' not in member.name or not member.name.endswith('.json'): continue
  counts['json']+=1
  try:
   d=json.load(f.extractfile(member)); p=member.name.split('/'); ix=p.index('results'); model,version=p[ix+1:ix+3]
   s=d['scores']['test']; s=[z for z in s if z.get('hf_subset','default')=='default' and isinstance(z.get('main_score'),(float,int)) and math.isfinite(z['main_score'])]
   if len(s)!=1: counts['ambiguous_or_absent']+=1; continue
   val=s[0]['main_score']
   if not 0<=val<=1:
    counts['out_of_range']+=1; rejected.append((model,version,d.get('task_name',''),str(d.get('dataset_revision','')),val,member.name)); continue
   task=d['task_name']; rev=d.get('dataset_revision')
   if not rev: counts['no_revision']+=1; continue
   rows.append((model,version,task,str(rev),val,d.get('mteb_version',''),member.name)); counts['retained']+=1
  except (KeyError,IndexError,TypeError,ValueError,json.JSONDecodeError): counts['invalid']+=1
x=pd.DataFrame(rows,columns=['model','version','task','revision','score','mteb_version','path']); x.to_parquet('data/mteb_scores.parquet',index=False)
pd.DataFrame(rejected,columns=['model','version','task','revision','score','path']).to_csv('data/out_of_range.csv',index=False)
print(counts, 'rows',len(x),'models',x.model.nunique(),'tasks',x.task.nunique()); print(x.groupby(['task','revision']).size().sort_values(ascending=False).head(60).to_string())
