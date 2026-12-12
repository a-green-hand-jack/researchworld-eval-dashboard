"""Parse published rectangular scores; represent each as an integer on [0,SCALE]."""
import json
import re
from pathlib import Path
from dataclasses import dataclass
import numpy as np
import pyarrow.parquet as pq

SCALE = 100_000_000
TASKS = ('IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO')

@dataclass
class Board:
    key: str
    ids: list
    tasks: list
    scores: np.ndarray
    excluded: int = 0
    flagged: int = 0
    names: list | None = None


def load():
    raw = Path('data/raw')
    names = sorted(n for n in json.loads(Path('data/sources.json').read_text()) if n.startswith('mmlu_mmlu_subject:'))
    tables=[]
    labels={}
    for file in names:
        data=json.loads((raw/file).read_text())
        j=[c['value'] for c in data['header']].index('EM')
        assert data['header'][j]['metadata']['run_group']=='MMLU All Subjects'
        d={}
        for row in data['rows']:
            keys = {re.search(r',model=([^,]+),',s)[1] for s in row[0]['run_spec_names']}
            assert len(keys)==1
            key, = keys
            assert key not in d
            labels[key]=row[0]['value']
            if isinstance(row[j]['value'],(int,float)) and np.isfinite(row[j]['value']):
                d[key]=row[j]['value']
        tables.append(d)
    union=set.union(*(set(d) for d in tables))
    ids=sorted(set.intersection(*(set(d) for d in tables)))
    h=np.array([[d[k] for d in tables] for k in ids])
    assert len(tables)==57 and len(ids)>1 and np.all((h>=0)&(h<=1))
    helm=Board('helm',ids,[n.split(':')[1][:-5] for n in names],np.rint(h*SCALE).astype('int64'),len(union)-len(ids),names=[labels[k] for k in ids])
    o=pq.read_table(raw/'open.parquet').to_pydict()
    ids=o['eval_name']; assert len(set(ids))==len(ids)
    order=np.argsort(ids)
    def get_board(key, raw=False, filter_flag=False):
        a=np.array([o[t+(' Raw' if raw else '')] for t in TASKS],dtype=float).T
        if not raw:
            assert np.nanmax(np.abs(a.mean(1)-o['Average ⬆️'])) < 1e-10
        complete=np.isfinite(a).all(1)
        flags=np.array(o['Flagged'], dtype=bool)
        eligible=complete & (~flags if filter_flag else True)
        use=order[eligible[order]]
        scale = 1 if raw else 100
        assert np.all((0<=a[use])&(a[use]<=scale))
        return Board(key,[ids[i] for i in use],list(TASKS),np.rint(a[use]*(SCALE/scale)).astype('int64'),int((~eligible).sum()),int(np.sum(flags[use])),[o['fullname'][i] for i in use])
    return {b.key:b for b in [helm,get_board('open'),get_board('open_unflagged',filter_flag=True),get_board('open_raw',raw=True)]}
