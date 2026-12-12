"""Extract immutable leaderboard entries; screening is left to split-local design."""
import collections as co
import json
import math
from pathlib import Path
import re
import tarfile
import numpy as np
import pandas as pd

DATA = Path('data')

def mteb():
    models = co.defaultdict(lambda: co.defaultdict(dict))
    counts = co.Counter()
    conflicts = set()
    variants = ('test', 'validation', 'dev')
    with tarfile.open(DATA/'mteb.tar.gz', 'r|gz') as tar:
        for mem in tar:
            parts = mem.name.split('/')
            if len(parts) != 5 or parts[1] != 'results' or not mem.isfile():
                continue
            _, _, model, rev, fname = parts
            if fname == 'model_meta.json' or not fname.endswith('.json'):
                continue
            counts['json_files'] += 1
            models[model][rev]  # include directories without eligible scores in attrition
            with tar.extractfile(mem) as handle:
                j = json.load(handle)
            if not isinstance(j, dict) or not isinstance(j.get('scores'), dict):
                counts['invalid_shape'] += 1
                continue
            task = j.get('task_name', fname[:-5]); dv = j.get('dataset_revision') or 'unknown'
            for sp in variants:
                entries = j['scores'].get(sp, [])
                if not isinstance(entries, list):
                    continue
                for e in entries:
                    langs = set(e.get('languages') or [])
                    score = e.get('main_score')
                    if langs not in ({'eng-Latn'}, {'en'}) or not isinstance(score, (int,float)) or not 0 <= score <= 1:
                        continue
                    slot = (task, sp, str(e.get('hf_subset','default')), str(dv))
                    key = (model,rev,slot)
                    if key in conflicts:
                        continue
                    if slot in models[model][rev] and models[model][rev][slot] != score:
                        counts['conflicting_cells_removed'] += 1
                        conflicts.add(key)
                        del models[model][rev][slot]
                        continue
                    models[model][rev][slot] = float(score)
    records = []; roster = []
    for model, by_rev in sorted(models.items()):
        rev = min(by_rev, key=lambda r: (-len({x[0] for x in by_rev[r]}), r=='external', r))
        if not by_rev[rev]:
            continue
        org = model.split('__')[0].lower()  # namespace proxy, not verified ancestry
        roster.append((model,org,rev))
        records.extend((model, *slot, val) for slot,val in by_rev[rev].items())
    df = pd.DataFrame(records, columns=['model','task','split','subset','revision','score'])
    df.sort_values(list(df.columns[:5])).to_csv(DATA/'mteb_entries.csv.gz', index=False, compression={'method':'gzip','mtime':0})
    pd.DataFrame(roster,columns=['model','group','model_revision']).to_csv(DATA/'mteb_models.csv', index=False)
    counts.update(source_models=len(models), parsed_models=len(roster), parsed_tasks=df.task.nunique(), entries=len(df))
    return dict(counts)

class Union:
    def __init__(self): self.p = {}
    def root(self,x):
        if x not in self.p: self.p[x] = x
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def link(self,x,y):
        a,b = sorted([self.root(x),self.root(y)]); self.p[b] = a

def openllm():
    df = pd.read_parquet(DATA/'open.parquet')
    cols = ['IFEval Raw','BBH Raw','MATH Lvl 5 Raw','GPQA Raw','MUSR Raw','MMLU-PRO Raw']
    uf = Union()
    # Link submitted models to their recorded base (including unsampled roots); drop flag only from scoring.
    for name,base in df[['fullname','Base Model']].itertuples(index=False,name=None):
        if not isinstance(name,str): continue
        n = name.lower(); uf.root(n)
        if isinstance(base,str) and re.fullmatch(r'[^/\s]+/[^/\s]+',base): uf.link(n,base.lower())
    x = df.loc[~df['Flagged'].fillna(True) & df.fullname.notna(), ['eval_name','fullname','Model sha','Precision','Submission Date',*cols]].copy()
    for c in cols: x[c] = x[c].where(x[c].between(0,1))
    x['coverage'] = x[cols].notna().sum(axis=1)
    x['canonical'] = x.fullname.str.lower()
    x = x.sort_values(['coverage','Submission Date','eval_name'], ascending=[False,True,True]).drop_duplicates('canonical')
    x = x[x.coverage>0].copy()
    x['group'] = x.canonical.map(uf.root)
    x = x.rename(columns={'canonical':'model',**{c:c.removesuffix(' Raw') for c in cols}})
    names = [c.removesuffix(' Raw') for c in cols]
    x.sort_values('model')[['model','group',*names]].to_csv(DATA/'open_matrix.csv',index=False)
    x.sort_values('model')[['model','group','eval_name','Model sha','Precision','Submission Date']].to_csv(DATA/'open_models.csv',index=False)
    return dict(source_models=len(df),parsed_models=len(x),parsed_tasks=len(cols),entries=int(x.coverage.sum()))

HELM_GROUPS = [
    ('phi',r'phi'), ('dbrx',r'dbrx'), ('deepseek',r'deepseek'), ('falcon',r'falcon'),
    ('gemma',r'gemma'), ('llama',r'llama'), ('mistral',r'mistral|mixtral'), ('olmo',r'olmo'),
    ('qwen',r'qwen'), ('arctic',r'arctic'), ('yi',r'yi'), ('ai21',r'jurassic|jamba'),
    ('luminous',r'luminous'), ('nova',r'amazon nova'), ('claude',r'claude'), ('command',r'command'),
    ('google_api',r'gemini|palm-2'), ('gpt',r'gpt'), ('solar',r'solar'), ('palmyra',r'palmyra')]

def helm():
    tab = next(t for t in json.loads((DATA/'helm.json').read_text()) if t['title']=='Accuracy')
    names = [h['value'] for h in tab['header'][2:]]
    rows = []
    for row in tab['rows']:
        n = row[0]['value']; grp, = [g for g,p in HELM_GROUPS if re.match(p,n.lower())]
        vals = [r.get('value') for r in row[2:]]
        rows.append([n,grp,*[v if isinstance(v,(int,float)) and 0<=v<=1 else np.nan for v in vals]])
    df = pd.DataFrame(rows,columns=['model','group',*names]).sort_values('model')
    df.to_csv(DATA/'helm_matrix.csv',index=False)
    return dict(source_models=len(rows),parsed_models=len(df),parsed_tasks=len(names),entries=int(df[names].notna().sum().sum()))

if __name__=='__main__':
    result = {k:fn() for k,fn in [('open',openllm),('helm',helm),('mteb',mteb)]}
    (DATA/'parse.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
