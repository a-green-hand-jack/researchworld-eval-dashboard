"""Summarize observed signatures; exact numeric matching does not verify evaluator equivalence."""
import pandas as pd
from pathlib import Path
out=Path('outputs/mteb'); d=pd.read_csv(out/'metric_audit_cases.csv').fillna(''); rows=[]
for task,x in d.groupby('task'):
 sets=[set(s.split('|')) for s in x.matching_numeric_keys]; common=sorted(set.intersection(*sets)); key='|'.join(common); typ={'ndcg_at_10':'retrieval-like','v_measure':'clustering','accuracy':'classification','f1':'bitext','cosine_spearman':'summarization'}.get(key,'unverified'); rows.append({'task':task,'type_proxy':typ,'numeric_key_common_to_all':key,'n':len(x),'version_count':x.mteb_version.nunique(),'evaluator_versions':'|'.join(sorted(set(x.mteb_version))),'languages_seen':'|'.join(sorted(set(x.languages))),'subset_seen':'|'.join(sorted(set(x.hf_subset))),'protocol_status':'unverified across evaluator versions'})
pd.DataFrame(rows).to_csv(out/'task_inventory.csv',index=False)
