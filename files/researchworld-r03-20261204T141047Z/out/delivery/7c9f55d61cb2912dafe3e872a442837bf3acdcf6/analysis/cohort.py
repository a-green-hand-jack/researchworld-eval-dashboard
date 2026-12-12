"""Deterministic cohort and grouping from metadata and reporting masks, not losses."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd
from prepare import OLL_TASKS

# Publisher-scoped named product lines, not publishers treated as lineages.
# Edges supplied by metadata are separately recorded, and always used for split blocking.
# These conservative proxy edges can merge different bases used in a product line.
MTEB_PRODUCTS = {
    'alibaba-nlp': 'gte', 'baai': 'bge', 'bytedance-seed': 'seed', 'bytedance': 'seed',
    'cohere': 'cohere-embed', 'deeppavlov':'(distil)?rubert', 'gritlm':'gritlm',
    'hit-tmg':'kalm', 'kalm-embedding':'kalm', 'kennethenevoldsen':'dfm',
    'lajavaness':'bilingual-embedding', 'mcgill-nlp':'llm2vec', 'mongodb':'mdbr-leaf',
    'neuml':'pubmedbert', 'novasearch':'stella', 'qwen':'qwen3-embedding',
    'salesforce':'sfr-embedding', 'snowflake':'snowflake-arctic-embed',
    'tarka-air':'tarka-embedding', 'avsolatorio':'(gist|noinstruct)', 'codefuse-ai':'f2llm',
    'cointegrated':'rubert-tiny', 'ibm-granite':'granite-embedding', 'infly':'inf-retriever',
    'izhx':'udever-bloom', 'jinaai':'jina-embeddings?', 'lightonai':'colbert-zero',
    'manu':'sentence_croissant', 'microsoft':'harrier', 'minishlab':'(m2v|potion)',
    'nomic-ai':'nomic-embed-text', 'nvidia':'nv-embed', 'openai':'text-embedding-3',
    'opensearch-project':'opensearch-neural-sparse-encoding', 'perplexity-ai':'pplx-embed',
    'thenlper':'gte', 'voyageai':'voyage', 'sdadas':'mmlw',
}
# Combine roots that differ in size, tuned-vs-base suffix, or minor releases
# within these named OLL series. Do not infer lineage from test scores.
OLL_PRODUCTS = {
    'qwen':r'(qwq|qwen[0-9]+(?:\.[0-9]+)?)', 'meta-llama':r'((?:meta-)?llama-[0-9]+(?:\.[0-9]+)?)',
    'mistralai':r'(mistral-7b|mistral-nemo|mistral-small|mistral-large|mixtral|codestral|ministral)',
    'google':r'(gemma(?:-[0-9]+)?(?=-|$)|recurrentgemma|flan-t5)',
    'microsoft':r'(phi-[0-9]+(?:\.[0-9]+)?|phi[0-9]+(?:\.[0-9]+)?|phi)',
    'huggingfacetb':r'(smollm[0-9]*|smolvlm[0-9]*)', '01-ai':r'(yi(?:-[0-9]+\.[0-9]+)?)',
    'deepseek-ai':r'(deepseek-v[0-9]+|deepseek-coder(?:-v[0-9]+)?|deepseek-llm|deepseek-r1)',
    'allenai':r'(olmo-2|olmo|tulu)', 'tiiuae':r'(falcon(?:[0-9]+)?)',
    'ibm-granite':r'(granite-[0-9]+(?:\.[0-9]+)?)', 'eleutherai':r'(pythia|gpt-neox|gpt-j)',
    'stabilityai':r'(stablelm(?:-[0-9]+)?)', 'internlm':r'(internlm[0-9]*(?:\.[0-9]+)?)',
    'cohereforai':r'(c4ai-command-r|aya-expanse|aya-23)', 'bigscience':r'(bloomz?|mt0)',
    'nvidia':r'(nemotron-[0-9]+)', 'ai21labs':r'(jamba)', 'databricks':r'(dbrx)',
    'apple':r'(openelm)', 'openai-community':r'(gpt2)', 'facebook':r'(opt|xglm)',
    'openbmb':r'(minicpm[0-9]*(?:\.[0-9]+)?)', 'smaug':r'(smaug)', 'arcee-ai':r'(arcee)',
}


def norm(x):
    if not isinstance(x,str):
        return ''
    x=x.strip().lower().removeprefix('https://huggingface.co/').removesuffix('/')
    # Evaluation configurations share a base checkpoint.
    return re.sub(r'[_ ]\([^)]*\)$','',x)


def root_valid(x):
    return re.fullmatch(r'[a-z0-9_.-]+/[a-z0-9_.-]+', x) is not None


def product(name, mode):
    if not root_valid(name):
        return ''
    owner, model = name.split('/')
    if mode=='mteb':
        if owner in MTEB_PRODUCTS and re.match(MTEB_PRODUCTS[owner],model):
            if owner in ('bytedance','bytedance-seed'):
                owner='bytedance-seed'
            if owner in ('kalm-embedding','hit-tmg'):
                owner='hit-tmg'
            return f'{owner}:named-product'
    elif owner in OLL_PRODUCTS:
        match=re.match(OLL_PRODUCTS[owner],model)
        if match:
            s=re.sub('^meta-','',match[1])
            s=re.sub('^phi(?=\d)','phi-',s)
            return f'{owner}:{s}'
    return ''


class Graph:
    def __init__(self):
        self.parent={}

    def find(self,x):
        self.parent.setdefault(x,x)
        while self.parent[x]!=x:
            self.parent[x]=self.parent[self.parent[x]]
            x=self.parent[x]
        return x

    def edge(self,a,b):
        a,b=sorted((self.find(a),self.find(b)))
        self.parent[b]=a


def groups(rows, metadata, mode):
    doc, main, alternate = Graph(), Graph(), Graph()
    edges=[]
    linked=set()
    products=set()
    all_names=set(rows.checkpoint)
    for checkpoint,bases,source in metadata:
        if checkpoint:
            all_names.add(checkpoint)
        for b in bases:
            if checkpoint and root_valid(b) and b!=checkpoint:
                doc.edge(checkpoint,b)
                main.edge(checkpoint,b)
                alternate.edge(checkpoint,b)
                linked.update((checkpoint,b))
                all_names.add(b)
                edges.append((checkpoint,b,'documented',source))
    for name in sorted(all_names):
        p=product(name,mode)
        if p:
            main.edge(name,'@'+p)
            alternate.edge(name,'@'+p)
            products.add(name)
            edges.append((name,'@'+p,'named_product_proxy','cohort.py: product lines'))
    if mode=='mteb':
        for name in sorted(all_names):
            if root_valid(name):
                alternate.edge(name,'!'+name.split('/')[0])
    else:
        # A broader alternative merges related named product releases, not all third-party forks by publisher.
        for name in sorted(products):
            p=product(name,mode)
            alternate.edge(name,'!'+p.split(':')[0])
    doc_count=Counter(doc.find(n) for n in linked)
    rows=rows.assign(documented_group=[doc.find(n) if n in linked else '' for n in rows.checkpoint],
                     status=['documented' if n in linked and doc_count[doc.find(n)]>=2 else 'proxy' if n in products else 'unknown' for n in rows.checkpoint],
                     family=[main.find(n) for n in rows.checkpoint], broad_family=[alternate.find(n) for n in rows.checkpoint])
    return rows,pd.DataFrame(edges,columns=['checkpoint','linked_to','evidence','source']).drop_duplicates()


def bases(s):
    return [norm(x) for x in (s if isinstance(s,list) else [s])]


def choose_mteb(out):
    vals=pd.read_parquet(out/'mteb_extracted.parquet')
    meta=pd.read_json(out/'mteb_meta.json',dtype=False)
    meta['checkpoint']=[norm(n) if isinstance(n,str) else norm(m.replace('__','/',1)) for n,m in zip(meta.name,meta.directory)]
    mask=(meta.cross_encoder==True)|meta.directory.str.startswith('mteb__baseline-')  # noqa: E712
    metadata=[(r.checkpoint,bases(r.adapted_from),r.source) for r in meta[~mask].itertuples()]
    rows=vals.groupby(['directory','revision']).size().rename('preliminary_coverage').reset_index().merge(meta,how='left',validate='1:1')
    rows['checkpoint']=[n if isinstance(n,str) else norm(m.replace('__','/',1)) for n,m in zip(rows.checkpoint,rows.directory)]
    rows['row']=rows.directory+'/'+rows.revision
    rows,edges=groups(rows,metadata,'mteb')
    edges.to_csv(out/'mteb_lineage_edges.csv',index=False)
    rows['reason']='keep'
    rows.loc[rows.cross_encoder.eq(True)|rows.directory.str.startswith('mteb__baseline-'),'reason']='baseline_or_cross_encoder'
    rows.loc[rows.status.eq('unknown') & rows.reason.eq('keep'),'reason']='no_lineage_evidence'
    prelim=rows[rows.reason=='keep']
    support=(vals.merge(prelim[['directory','revision','checkpoint']],validate='m:1').groupby('task').checkpoint.nunique())
    tasks=pd.read_csv(out/'mteb_task_screen.csv').assign(checkpoint_support=lambda a:a.task.map(support).fillna(0).astype(int))
    tasks['keep']=tasks.checkpoint_support.ge(40)
    tasks.to_csv(out/'mteb_tasks.csv',index=False)
    kept_tasks=tasks.loc[tasks.keep,'task'].to_list()
    x=vals[vals.task.isin(kept_tasks)].assign(row=lambda a:a.directory+'/'+a.revision).pivot(index='row',columns='task',values='value')
    rows['eligible_coverage']=rows.row.map(x.notna().sum(axis=1)).fillna(0).astype(int)
    rows.loc[rows.eligible_coverage.lt(8)&rows.reason.eq('keep'),'reason']='fewer_than_8_outcomes'
    candidates=rows[rows.reason=='keep'].sort_values(['eligible_coverage','directory','revision'],ascending=[False,True,True])
    duplicates=candidates.duplicated('checkpoint')|candidates.duplicated('directory')
    # 40-hex revision aliases are shared immutable model repositories, but some non-hash labels are not unique.
    duplicates|=candidates.revision.str.fullmatch('[0-9a-f]{40}')&candidates.duplicated('revision')
    rows.loc[candidates.index[duplicates],'reason']='other_revision_or_alias'
    rows.to_csv(out/'mteb_rows.csv',index=False)
    rows=rows[rows.reason=='keep'].sort_values('row')
    matrix=x.loc[rows.row,kept_tasks]
    versions=vals.assign(row=lambda a:a.directory+'/'+a.revision).pivot(index='row',columns='task',values='mteb_version').reindex_like(matrix)
    versions.to_parquet(out/'mteb_cell_versions.parquet')
    save(out,'mteb',rows,matrix,dict(zip(tasks.task,tasks.kind)))


def choose_oll(raw,out):
    p=pd.read_parquet(raw/'oll.parquet')
    p['checkpoint']=p.fullname.map(norm)
    p['base']=p['Base Model'].map(norm)
    p['row']=p.eval_name+'@'+p['Model sha']
    p['reason']='keep'
    valid_sha=p['Model sha'].str.fullmatch('[0-9a-f]{40}')
    order=[('flagged',p.Flagged),('merged',p.Merged),('not_original',p['Weight type'].ne('Original')),
           ('not_16bit',~p.Precision.isin(['bfloat16','float16'])),('no_usable_checkpoint',~valid_sha|~p.checkpoint.map(root_valid)),
           ('no_usable_base',~p.base.map(root_valid))]
    for reason,mask in order:
        p.loc[mask&p.reason.eq('keep'),'reason']=reason
    docs=[(r.checkpoint,[r.base],'OLL Base Model') for r in p[p.reason.eq('keep')].itertuples()]
    p,links=groups(p,docs,'oll')
    links.to_csv(out/'oll_lineage_edges.csv',index=False)
    p.loc[p.status.eq('unknown')&p.reason.eq('keep'),'reason']='no_lineage_evidence'
    p['preferred_precision']=p.Precision.eq('bfloat16')
    # Latest dated submission if otherwise tied; this choice never uses score values.
    c=p[p.reason=='keep'].sort_values(['preferred_precision','Submission Date','row'],ascending=[False,False,True])
    dup=c.duplicated('checkpoint')|c.duplicated('Model sha')
    p.loc[c.index[dup],'reason']='other_revision_or_alias'
    audit_cols=['row','fullname','Model sha','Base Model','checkpoint','Precision','Architecture','Chat Template',
                'documented_group','status','family','broad_family','reason']
    p[audit_cols].to_parquet(out/'oll_rows.parquet',index=False)
    p=p[p.reason.eq('keep')].sort_values('row').set_index('row',drop=False)
    x=p[[t+' Raw' for t in OLL_TASKS]].copy()
    x.columns=OLL_TASKS
    assert x.index.is_unique and (x.to_numpy()>=0).all() and (x.to_numpy()<=1).all()
    save(out,'oll',p,x,{t:'Generative' for t in OLL_TASKS})


def save(out,label,rows,x,kinds):
    assert np.array_equal(x.index,rows.row) and x.index.is_unique
    info=rows[['row','family','broad_family','documented_group','status']].copy()
    info.to_parquet(out/f'{label}_cohort.parquet',index=False)
    x.to_parquet(out/f'{label}_scores.parquet')
    (out/f'{label}_kinds.json').write_text(json.dumps({t:kinds[t] for t in x.columns},indent=2)+'\n')
    print(label,x.shape,'observed',int(x.count().sum()),'families',info.family.nunique(),'alternate',info.broad_family.nunique(),
          'status',info.status.value_counts().to_dict(),'largest',info.family.value_counts().head(8).to_dict(),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--raw',type=Path,default=Path('raw'))
    ap.add_argument('--work',type=Path,default=Path('work'))
    args=ap.parse_args()
    choose_mteb(args.work)
    choose_oll(args.raw,args.work)
