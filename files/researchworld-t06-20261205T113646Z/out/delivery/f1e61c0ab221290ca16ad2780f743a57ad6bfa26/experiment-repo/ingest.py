"""Audited preprocessing without writing conversation text to results."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

PRIMARY_SEED = 52493
REPEAT_SEEDS = tuple(range(52500, 52530))
# Row labels in canonical orientation: +1 first wins, -1 second wins, 0 tie.

@dataclass
class View:
    name: str
    names: tuple
    i: np.ndarray
    j: np.ndarray
    y: np.ndarray
    source: np.ndarray
    keys: tuple = ()
    question: np.ndarray | None = None
    inconsistent: np.ndarray | None = None
    seed: int | None = None
    author: np.ndarray | None = None

    def ledger(self):
        edges, counts = np.unique(np.column_stack((self.i,self.j)), axis=0, return_counts=True)
        return dict(view=self.name, models=list(self.names), N=len(self.y),
                    decisive=int(np.count_nonzero(self.y)), ties=int(np.sum(self.y == 0)),
                    inconsistent_ties=int(self.inconsistent.sum()) if self.inconsistent is not None else None,
                    human_author=int(self.author.sum()) if self.author is not None else None,
                    human_expert=int((~self.author).sum()) if self.author is not None else None,
                    questions=int(len(np.unique(self.question))) if self.question is not None else None,
                    seed=self.seed, edges=[dict(a=self.names[a],b=self.names[b],N=int(n)) for (a,b),n in zip(edges,counts)])


def arena(root):
    df = pd.read_csv(Path(root)/'arena.csv', usecols=['id','model_a','model_b','winner_model_a','winner_model_b','winner_tie'])
    a,b = df.model_a, df.model_b
    labels = df[['winner_model_a','winner_model_b','winner_tie']]
    masks = dict(invalid_id=df.id.isna()|df.id.duplicated(keep=False),
                 invalid_model=a.isna()|b.isna()|(a=='')|(b==''), self_pair=a==b,
                 invalid_label=~(labels.isin([0,1]).all(axis=1)&(labels.sum(axis=1)==1)))
    keep = ~np.logical_or.reduce(list(masks.values()))
    names = tuple(sorted(set(a[keep])|set(b[keep])))
    lookup = {name:i for i,name in enumerate(names)}
    i,j = a[keep].map(lookup).to_numpy(), b[keep].map(lookup).to_numpy()
    y = (df.winner_model_a-df.winner_model_b)[keep].to_numpy() * np.where(i<j,1,-1)
    view = View('arena',names,np.minimum(i,j),np.maximum(i,j),y,df.id[keep].to_numpy())
    return view, dict(raw=len(df), included=int(keep.sum()), removed=int((~keep).sum()),
                      flagged={key:int(val.sum()) for key,val in masks.items()})


def read_mt(path):
    records, dropped = [], Counter()
    raw = pq.read_table(path).to_pylist()
    for row, r in enumerate(raw):
        a,b = r['model_a'],r['model_b']
        label = r['winner']
        if not a or not b or a==b or r['question_id'] is None or r['turn'] not in (1,2):
            dropped['invalid_key'] += 1
            continue
        if label not in ('model_a','model_b','tie','tie (inconsistent)') or not r['judge']:
            dropped['invalid_label_or_judge'] += 1
            continue
        ca,cb = r['conversation_a'],r['conversation_b']
        s = int(label=='model_a')-int(label=='model_b')
        if a > b:
            a,b,ca,cb,s = b,a,cb,ca,-s
        # Exact equality of role/content and turn order in the entire archived lists;
        # never compares generated text across different models or normalizes strings.
        conv = tuple(tuple((m['role'],m['content']) for m in c) for c in (ca,cb)) if ca and cb else None
        key = (r['question_id'],r['turn'],a,b)
        records.append((key,s,row,r['judge'],label=='tie (inconsistent)',conv))
    return records, dict(raw=len(raw), valid=len(records), dropped=dict(dropped))


def priority(domain, seed, item):
    blob = repr((domain,seed,item)).encode('utf-8')
    return hashlib.sha256(blob).digest()


class MT:
    def __init__(self, root):
        self.hr,self.gledger = read_mt(Path(root)/'human.parquet')
        self.gr,self.jledger = read_mt(Path(root)/'gpt4_pair.parquet')
        self.models = tuple(sorted({m for r in self.hr+self.gr for m in r[0][2:]}))
        self.h, self.g = defaultdict(list), {}
        for r in self.gr:
            if r[0] in self.g:
                raise ValueError(f'duplicate GPT key: {r[0]}')
            self.g[r[0]] = r
        shared = set()
        mismatch = 0
        for r in self.hr:
            if r[0] in self.g:
                shared.add(r[0])
                if r[5] is not None and r[5] == self.g[r[0]][5]:
                    self.h[r[0]].append(r)
                else:
                    mismatch += 1
        self.keys = tuple(sorted(self.h))
        self.by_pair = defaultdict(list)
        for key in self.keys:
            self.by_pair[key[2:]].append(key)
        self.ledger = dict(human=self.gledger,gpt=self.jledger,
                           human_unique_keys=len({r[0] for r in self.hr}), gpt_unique_keys=len(self.g),
                           shared_keys_before_content=len(shared),
                           exact_matched_keys=len(self.keys), shared_keys_no_exact_match=len(shared-set(self.keys)),
                           human_rows_no_gpt_key=sum(r[0] not in self.g for r in self.hr),
                           human_rows_on_shared_key_content_mismatch=mismatch,
                           human_matched_rows=sum(map(len,self.h.values())),
                           human_matched_extra_rows=sum(len(v)-1 for v in self.h.values()),
                           human_keys_multiple_matched_rows=sum(len(v)>1 for v in self.h.values()),
                           gpt_keys_without_exact_matched_human=len(self.g)-len(self.keys),
                           matched_human_multiplicity=dict(sorted(Counter(map(len,self.h.values())).items())),
                           human_original_roles=dict(Counter(r[3].split('_')[0] for r in self.hr)),
                           exact_cells=[dict(question=k[0],turn=k[1],a=k[2],b=k[3],gpt_row=self.g[k][2],
                                             human_eligible_rows=[r[2] for r in self.h[k]]) for k in self.keys])

    def make(self, name, rows, seed=None):
        ix = {model:i for i,model in enumerate(self.models)}
        return View(name,self.models,np.array([ix[r[0][2]] for r in rows]),np.array([ix[r[0][3]] for r in rows]),
                    np.array([r[1] for r in rows]),np.array([r[2] for r in rows]),tuple(r[0] for r in rows),
                    np.array([r[0][0] for r in rows]),np.array([r[4] for r in rows],dtype=bool),seed,
                    np.array([r[3].startswith('author_') for r in rows],dtype=bool) if name.endswith('_human') else None)

    def original(self):
        return self.make('mt_original_human',self.hr),self.make('mt_original_gpt',self.gr)

    def choose_keys(self, scheme, seed):
        if scheme in ('common','drop_inconsistent','oracle'):
            if scheme == 'drop_inconsistent':
                return tuple(k for k in self.keys if not self.g[k][4])
            if scheme == 'oracle':
                # first cell per pair and second cell on the alphabetically first pair
                return tuple(sorted(k for idx,p in enumerate(sorted(self.by_pair)) for k in self.by_pair[p][:2 if idx==0 else 1]))
            return self.keys
        pairs = sorted(self.by_pair)
        a = np.array([len(self.by_pair[p]) for p in pairs])
        n = int(a.min())*len(pairs)
        if scheme == 'balanced':
            quota = np.full(len(pairs),a.min())
        elif scheme == 'natural':
            quota, rem = divmod(n*a,a.sum())
            for t in sorted(range(len(pairs)),key=lambda t:(-rem[t],pairs[t]))[:n-int(quota.sum())]:
                quota[t] += 1
        else:
            raise ValueError(scheme)
        assert quota.sum()==n and np.all(quota<=a)
        return tuple(sorted(k for p,q in zip(pairs,quota) for k in sorted(self.by_pair[p],key=lambda k:priority('cell',seed,k))[:q]))

    def matched(self, scheme='common', seed=PRIMARY_SEED):
        keys = self.choose_keys(scheme,seed)
        h = [min(self.h[k],key=lambda r:priority('human',seed,(k,r[2]))) for k in keys]
        return (self.make(f'mt_{scheme}_human',h,seed),self.make(f'mt_{scheme}_gpt',[self.g[k] for k in keys],seed))
