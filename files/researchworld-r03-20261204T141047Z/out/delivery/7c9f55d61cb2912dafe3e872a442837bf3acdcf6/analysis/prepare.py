"""Pinned, score-blind roster and cohort construction except fixed parsing/range checks."""
import argparse
import ast
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import tarfile

import numpy as np
import pandas as pd

OLL_TASKS = ['IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO']


def ast_lit(node, default=None):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError):
        return default


def kwargs(call):
    return {k.arg: k.value for k in call.keywords if k.arg is not None}


def catalogue(path):
    task_defs = defaultdict(list)
    with tarfile.open(path, 'r|gz') as f:
        for member in f:
            p = member.name.split('/', 1)[-1]
            if not member.isfile() or not p.endswith('.py'):
                continue
            if p == 'mteb/benchmarks/benchmarks/benchmarks.py':
                tree = ast.parse(f.extractfile(member).read())
                en = next(x.value for x in tree.body if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name) and x.targets[0].id=='MTEB_EN')
                roster = {}
                for call in ast.walk(kwargs(en)['tasks']):
                    if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name):
                        continue
                    if call.func.id=='get_tasks':
                        roster.update({n:None for n in ast.literal_eval(kwargs(call)['tasks'])})
                    if call.func.id=='get_task':
                        roster[ast.literal_eval(call.args[0])]=ast.literal_eval(kwargs(call)['hf_subsets'])[0]
            if not p.startswith('mteb/tasks/') or p.endswith('__init__.py'):
                continue
            tree = ast.parse(f.extractfile(member).read())
            known = {}
            for node in tree.body:
                if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name):
                    found = ast_lit(node.value)
                    if isinstance(found,dict):
                        known[node.targets[0].id] = found
            for node in ast.walk(tree):
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='TaskMetadata':
                    d = {}
                    for k in node.keywords:
                        if not k.arg and isinstance(k.value,ast.Name):
                            d.update(known.get(k.value.id,{}))
                        elif not k.arg and isinstance(k.value,ast.Dict):
                            d.update(ast_lit(k.value,{}))
                        else:
                            d[k.arg] = ast_lit(k.value)
                    task_defs[d.get('name')].append(dict(source=p, **d))
    out={}
    for n,s in roster.items():
        items=task_defs[n]
        assert len(items)==1, (n,items)
        item=items[0]
        metric=item.get('main_score')
        if not metric:
            # The hard-negative tasks inherit the retrieval metric from a shared dictionary
            # interleaving nonliteral fields; read the reviewed explicit exceptions below.
            metric=METRIC_EXCEPTIONS[n]
        out[n]=dict(task=n, dataset=item['dataset']['path'], revision=item['dataset']['revision'], split='test',
                    subset=s or ('en' if n in {'MassiveIntentClassification','MassiveScenarioClassification','MTOPDomainClassification'} else 'default'),
                    metric=metric, kind=item.get('type') or TYPE_EXCEPTIONS[n],
                    lo=-1 if any(a in metric for a in ['spearman','pearson']) else 0, hi=1, source=item['source'])
    return out


METRIC_EXCEPTIONS={'FEVERHardNegatives':'ndcg_at_10','ClimateFEVERHardNegatives':'ndcg_at_10',
                   'HotpotQAHardNegatives':'ndcg_at_10'}
TYPE_EXCEPTIONS={n:'Retrieval' for n in METRIC_EXCEPTIONS}


def english_scores(rules, record):
    data=record.get('scores',{}).get(rules['split'],[])
    if not isinstance(data,list):
        return None,'schema'
    subset=rules['subset']
    p=[a for a in data if isinstance(a,dict) and a.get('hf_subset')==subset]
    if len(p)!=1:
        return None,'split_or_subset'
    a=p[0]
    if set(a.get('languages') or ())!={'eng-Latn'}:
        return None,'language'
    x,y=a.get(rules['metric']),a.get('main_score')
    if not (isinstance(x,(float,int)) and isinstance(y,(float,int)) and np.isfinite(x) and abs(x-y)<=1e-7):
        return None,'metric'
    if not rules['lo']<=x<=1:
        return None,'range'
    v=re.match(r'^(\d+)\.(\d+)\.(\d+)', str(record.get('mteb_version','')))
    if not v or tuple(map(int,v.groups())) < (1,14,0):
        return None,'version'
    return (x-rules['lo'])/(1-rules['lo']),'keep'


def mteb_source(raw, out):
    roster=catalogue(raw/'mteb-code.tar.gz')
    task_stats=defaultdict(Counter)
    versions=defaultdict(Counter)
    catalogue_count=Counter()
    catalogue_dirs=set()
    rows_meta={}
    evaluations={}
    with tarfile.open(raw/'mteb.tar.gz','r|gz') as f:
        for member in f:
            p=member.name.split('/')
            if len(p)>=3 and p[1]=='results':
                catalogue_dirs.add(p[2])
            if len(p)!=5 or p[1]!='results' or not member.isfile() or not p[-1].endswith('.json'):
                continue
            model, rev, file=p[2:]
            key=(model,rev)
            catalogue_count[file[:-5]]+=1
            if file!='model_meta.json' and file[:-5] not in roster:
                continue
            try:
                record=json.load(f.extractfile(member))
            except (ValueError, UnicodeError):
                task_stats[file[:-5]]['json']+=1
                continue
            if file=='model_meta.json':
                rows_meta[key]=record
                continue
            task=file[:-5]
            rule=roster[task]
            if record.get('task_name')!=task:
                task_stats[task]['task_name']+=1
                continue
            if record.get('dataset_revision')!=rule['revision']:
                task_stats[task]['dataset_revision']+=1
                continue
            value, why=english_scores(rule,record)
            task_stats[task][why]+=1
            if why=='keep':
                version=str(record['mteb_version'])
                versions[task][version]+=1
                evaluations[(model,rev,task)] = (value,version)
    if not out.exists():
        out.mkdir(parents=True)
    pd.DataFrame([dict(**rule, **{f'n_{k}':v for k,v in task_stats[n].items()}) for n,rule in roster.items()]).sort_values('task').fillna(0).to_csv(out/'mteb_task_screen.csv',index=False)
    pd.DataFrame([(t,k,n) for t,vs in versions.items() for k,n in sorted(vs.items())],columns=['task','mteb_version','cells']).to_csv(out/'mteb_versions.csv',index=False)
    # Save extraction once, separately from cohort locking.
    vals=pd.DataFrame([(m,r,t,v,ver) for (m,r,t),(v,ver) in sorted(evaluations.items())],columns=['directory','revision','task','value','mteb_version'])
    vals.to_parquet(out/'mteb_extracted.parquet',index=False)
    meta=[dict(directory=m, revision=r, name=o.get('name'), adapted_from=o.get('adapted_from'), reference=o.get('reference'),
               release_date=o.get('release_date'), superseded_by=o.get('superseded_by'), cross_encoder=o.get('is_cross_encoder'),
               source=f'results/{m}/{r}/model_meta.json') for (m,r),o in sorted(rows_meta.items())]
    (out/'mteb_meta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1)+'\n')
    (out/'mteb_source_counts.json').write_text(json.dumps(dict(model_directories=len(catalogue_dirs),files=sum(catalogue_count.values()),task_filenames=len(catalogue_count)-int('model_meta' in catalogue_count), metadata=len(rows_meta), v2_tasks=len(roster), compatible_cells=len(vals)),indent=2)+'\n')


def main():
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--raw',type=Path,default=Path('raw'))
    ap.add_argument('--out',type=Path,default=Path('work'))
    opts=ap.parse_args()
    mteb_source(opts.raw,opts.out)


if __name__=='__main__':
    main()
