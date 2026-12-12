"""Lock task and model cohorts using provenance and availability, not score values."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from ingest import OLL_TASKS
from card_metadata import candidate_versions

PROVENANCE = Path(__file__).resolve().parents[1]/'provenance'


def slug(s):
    return s.strip().removeprefix('https://huggingface.co/').lower()


class Graph:
    def __init__(self, nodes):
        self.p = {slug(n):slug(n) for n in nodes}

    def find(self, n):
        n = slug(n)
        self.p.setdefault(n,n)
        if self.p[n] != n:
            self.p[n] = self.find(self.p[n])
        return self.p[n]

    def link(self, a, b):
        a, b = sorted((self.find(a),self.find(b)))
        self.p[b] = a


def mteb_groups(models, registry):
    cards = json.loads((PROVENANCE/'mteb_cards.json').read_text())['records']
    rules = list(pd.read_csv(PROVENANCE/'mteb_series.tsv', sep='\t').itertuples(index=False))
    nodes = sorted({slug(x) for x in models.model} | {slug(x) for x in registry.model}
                   | {slug(r['model']) for r in cards}
                   | {slug(p) for r in cards for p in r.get('base_models',[])})
    lineage, exact, broad = [Graph(nodes) for _ in range(3)]
    evidence = []
    relevant = set()
    verified = set()
    evaluated = dict(zip(models.model,models.model_revision))

    def link(a,b,confidence,source,why):
        a, b = slug(a), slug(b)
        if a == b:
            return
        evidence.append(dict(model=a, related=b, confidence=confidence, source=source, why=why))
        broad.link(a,b)
        if confidence != 'broad':
            lineage.link(a,b)
            relevant.update([a,b])
        if confidence == 'verified':
            exact.link(a,b)
            verified.update([a,b])

    for r in cards:
        for base in r.get('base_models',[]):
            matched = (r['regime'] == 'evaluated_revision'
                       and r.get('returned_sha') == evaluated.get(r['model']))
            link(r['model'],base,'verified' if matched else 'proxy',r['source_url'],
                 r['regime']+' public card base_model, SHA='+str(r.get('returned_sha')))
    for row in registry.itertuples(index=False):
        if not isinstance(row.adapted_from,str) or row.adapted_from.startswith('/'):
            continue  # local training-machine paths are not global identities
        matched = isinstance(row.revision,str) and row.revision == evaluated.get(row.model)
        link(row.model,row.adapted_from,'verified' if matched else 'proxy',row.source,
             'registry adapted_from, declared revision='+str(row.revision))
    for node in list(lineage.p):
        for r in rules:
            if re.search(r.pattern,node):
                link(node,'series:'+r.series,'proxy' if r.level == 'primary' else 'broad',
                     'mteb_series.tsv:'+r.series,r.basis)
    # Exact checkpoint hashes can connect mirrors across publishers, never the word 'external'.
    for rev, df in models.groupby('model_revision'):
        if re.fullmatch('[a-f0-9]{40}',rev) and len(df)>1:
            for a in df.model.iloc[1:]:
                link(df.model.iloc[0],a,'verified','pinned MTEB archive',f'identical checkpoint git revision {rev}')
    labels = []
    for r in models.itertuples(index=False):
        node = slug(r.model)
        labels.append(dict(model=r.model, model_revision=r.model_revision,
                           family=lineage.find(node) if node in relevant else 'unknown',
                           family_broad=broad.find(node) if node in relevant else 'unknown',
                           verified_group=exact.find(node) if node in verified else '',
                           provenance='verified' if node in verified else 'proxy' if node in relevant else 'unknown'))
    return pd.DataFrame(labels), pd.DataFrame(evidence).sort_values(['model','related','source'])


def write_matrix(scores, meta, task, out, name):
    meta = meta.reset_index(drop=True)
    task = task.reset_index(drop=True)
    x = scores.reindex(index=meta.model,columns=task.task).to_numpy(dtype=np.float64)
    assert not meta.model.duplicated().any() and not task.task.duplicated().any()
    np.save(out/f'{name}_matrix.npy',x,allow_pickle=False)
    meta.to_csv(out/f'{name}_rows.csv',index=False)
    task.to_csv(out/f'{name}_roster.csv',index=False)
    print(name, 'rows×tasks', x.shape, 'observed', int(np.isfinite(x).sum()), 'groups',
          meta.family.nunique(), 'largest',meta.family.value_counts().head(8).to_dict(),
          'labels', meta.provenance.value_counts().to_dict(), flush=True)


def mteb(prepared):
    models, _ = candidate_versions(prepared)
    registry = pd.read_csv(prepared/'mteb_registry_models.csv')
    models = models[models.available.ge(8) & ~models.model.str.startswith('mteb/baseline')].copy()
    labels, evidence = mteb_groups(models, registry)
    labels.to_csv(prepared/'mteb_lineage.csv',index=False)
    evidence.to_csv(prepared/'mteb_lineage_edges.csv',index=False)
    cells = pd.read_parquet(prepared/'mteb_endpoints.parquet')
    tasks = pd.read_csv(prepared/'mteb_tasks.csv')
    cells = cells.query('status == "ok"').merge(models,on=['model','model_revision'])
    tasks = tasks[tasks.superseded_by.isna()].copy()
    scores = cells.pivot(index='model',columns='task',values='score').reindex(columns=tasks.task)
    mask = scores.notna()
    def filter_masks(c, allowed):
        use_rows = allowed
        use_tasks = c.columns
        while True:
            data = c.loc[use_rows, use_tasks]
            group = labels.set_index('model').loc[data.index,'family']
            keep = (data.sum(axis=0).ge(20) & data.groupby(group).any().sum(axis=0).ge(5))
            new_tasks = data.columns[keep]
            new_rows = data.index[data.loc[:,new_tasks].sum(axis=1).ge(8)]
            if len(new_tasks) == len(use_tasks) and len(new_rows)==len(use_rows):
                return new_rows,new_tasks
            use_rows,use_tasks = new_rows,new_tasks
    rows, cols = filter_masks(mask, labels.loc[labels.family.ne('unknown'),'model'])
    task_meta = tasks.set_index('task').loc[cols].reset_index()
    # Full names and reasons for rows that didn't enter the main estimand.
    cat = pd.read_csv(prepared/'mteb_archive_models.csv').merge(models.assign(chosen=True),how='left')
    cat['cohort'] = np.where(cat.model.isin(rows) & cat.chosen.eq(True),'primary',
                             np.where(cat.chosen.eq(True),'nonprimary_selected_revision','excluded_revision_or_low_coverage'))
    cat.to_csv(prepared/'mteb_revision_audit.csv',index=False)
    task_audit = tasks[['task','task_type']].merge(mask.sum().rename('chosen_revision_available'),left_on='task',right_index=True)
    task_audit['in_primary'] = task_audit.task.isin(cols)
    task_audit.to_csv(prepared/'mteb_roster_audit.csv',index=False)
    primary = labels.set_index('model').loc[rows].reset_index()
    write_matrix(scores, primary, task_meta, prepared, 'mteb')
    # Verified rows use the full blocking component, not smaller components that could reintroduce leakage.
    write_matrix(scores, primary[primary.provenance.eq('verified')], task_meta, prepared, 'mteb_verified')
    broad = primary.assign(family=primary.family_broad)
    write_matrix(scores,broad,task_meta,prepared,'mteb_broad')
    # Unknown rows excluded from primary, jointly blocked and only one macro-family in this stress test.
    inc = labels[mask.loc[labels.model,cols].sum(axis=1).to_numpy() >= 8]
    write_matrix(scores,inc,task_meta,prepared,'mteb_unknown_block')
    # Higher-support endpoints and complete rows define a different sub-population.
    dense_task = mask.loc[rows,cols].mean().ge(.80)
    dense_cols = dense_task.index[dense_task]
    dense_rows = mask.loc[rows,dense_cols].all(axis=1)
    write_matrix(scores,primary[primary.model.isin(dense_rows.index[dense_rows])],
                 task_meta[task_meta.task.isin(dense_cols)],prepared,'mteb_dense')
    # Score comparability check for logged package versions; retain fixed original task roster.
    known = cells[cells.mteb_version.notna()].pivot(index='model',columns='task',values='score')
    kept = known.reindex(index=primary.model,columns=cols).notna().sum(axis=1).ge(8)
    write_matrix(known,primary[primary.model.isin(kept.index[kept])], task_meta,prepared,'mteb_logged_version')


def oll_root(base, rules):
    for r in rules:
        if not re.search(r.pattern,base):
            continue
        checkpoint = base
        if r.checkpoint_rule in {'chat','llama','qwen'}:
            checkpoint = re.sub(r'(-instruct|-chat|-base|-hf|-16k|-32k|-200k)+$','',base)
            if r.checkpoint_rule == 'llama':
                checkpoint = re.sub(r'^(nousresearch|meta-llama)/(meta-)?','meta-llama/',checkpoint)
        elif r.checkpoint_rule == 'it':
            checkpoint = re.sub(r'-(it|pt)$','',base)
        elif r.checkpoint_rule == 'nemo':
            checkpoint = re.sub(r'-(instruct|base)-','-',base)
        elif r.checkpoint_rule == 'phi3':
            checkpoint = re.sub(r'-(4k|128k)-(instruct|base)$','',base)
            checkpoint = re.sub(r'-(instruct|base)$','',checkpoint)
        elif r.checkpoint_rule == 'distill-qwen':
            size = re.search(r'-([\d.]+)b$',base)[1]
            checkpoint = 'qwen/qwen2.5'+('-math' if size in {'1.5','7'} else '')+'-'+size+'b'
        elif r.checkpoint_rule == 'distill-llama':
            size = re.search(r'-(\d+)b$',base)[1]
            checkpoint = 'meta-llama/llama-3.'+('1' if size == '8' else '3')+'-'+size+'b'
        return r.series,checkpoint,r.basis
    return 'unknown','','Unrecognized/opaque Base Model root, not a singleton'


def oll(raw, prepared):
    x = pd.read_parquet(raw/'oll.parquet')
    rules = list(pd.read_csv(PROVENANCE/'oll_series.tsv',sep='\t').itertuples(index=False))
    scores = x[[c+' Raw' for c in OLL_TASKS]].to_numpy()
    good = np.isfinite(scores).all(axis=1) & (scores>=0).all(axis=1) & (scores<=1).all(axis=1)
    x['reason'] = np.select([x.Flagged, ~x.Precision.isin(['bfloat16','float16']),
                             x.Merged | x.Type.str.contains('merges',na=False) | x['Base Model'].str.contains(r'\(Merge\)',na=False),
                             ~x['Model sha'].str.fullmatch('[a-f0-9]{40}',na=False), ~good],
                            ['flagged','precision','merge_or_opaque_merge_lineage','missing_checkpoint_sha',
                             'missing_or_out_of_range'], default='ok')
    x = x.assign(model=x.fullname,model_revision=x['Model sha'],
                 base=x['Base Model'].str.casefold().fillna(''),
                 precision_rank=x.Precision.map({'bfloat16':0,'float16':1}).fillna(2))
    ids = x.base.map(lambda base: oll_root(base,rules))
    x[['family','verified_group','basis']] = pd.DataFrame(ids.tolist(),index=x.index)
    x['provenance'] = np.where(x.family.eq('unknown'),'unknown','verified')
    # Family grouping beyond exact recorded checkpoint is a series proxy, regardless of exact sibling status.
    x['family_broad'] = x.family.replace({'qwen2.5':'qwen2','qwen1.5':'qwen2','llama2':'llama3',
                                           'gemma2':'gemma1','gemma3':'gemma1','phi2':'phi1','phi3':'phi1','phi4':'phi1',
                                           'mistral-nemo':'mistral7b','mistral-small':'mistral7b','mixtral':'mistral7b',
                                           'smollm2':'smollm1','olmo2':'olmo1','olmoe':'olmo1'})
    eligible = x[x.reason.eq('ok')].sort_values(['model','precision_rank','Submission Date','model_revision','eval_name'],
                                               ascending=[True,True,False,True,True])
    # One public model name first, then exact revision aliases across names; no score-based deduplication.
    eligible = eligible.drop_duplicates('model')
    assert eligible.model_revision.str.fullmatch('[a-f0-9]{40}').all()
    eligible = eligible.sort_values(['provenance','model'],ascending=[False,True]).drop_duplicates('model_revision').sort_values('model')
    x.loc[x.reason.eq('ok') & ~x.index.isin(eligible.index),'reason'] = 'duplicate_model_or_checkpoint'
    x.loc[x.reason.eq('ok') & x.family.eq('unknown'),'reason'] = 'unresolved_root'
    primary = eligible[eligible.family.ne('unknown')].copy()
    auditcols = ['model','model_revision','Base Model','Architecture','Precision','Submission Date','Generation',
                 'family','family_broad','verified_group','basis','provenance','reason']
    x[auditcols].to_csv(prepared/'oll_lineage_audit.csv',index=False)
    task = pd.DataFrame(dict(task=OLL_TASKS, metric=[c+' Raw' for c in OLL_TASKS],lower=0,upper=1,
                             task_type=['instruction','reasoning','math','science','reasoning','knowledge']))
    scores = eligible.set_index('model')[[c+' Raw' for c in OLL_TASKS]].rename(columns=lambda s:s[:-4])
    write_matrix(scores,primary[[c for c in auditcols if c!='reason']],task,prepared,'oll')
    broad = primary.assign(family=primary.family_broad)
    write_matrix(scores,broad[[c for c in auditcols if c!='reason']],task,prepared,'oll_broad')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--prepared', type=Path, required=True)
    a = p.parse_args()
    mteb(a.prepared)
    oll(a.raw,a.prepared)


if __name__ == '__main__':
    main()
