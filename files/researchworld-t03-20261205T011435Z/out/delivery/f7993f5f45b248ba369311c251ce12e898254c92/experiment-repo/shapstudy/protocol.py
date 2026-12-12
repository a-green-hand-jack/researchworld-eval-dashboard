"""Shared definitions for the development lock, calibration and held-out run."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .data import key
from .game import Game, exact_enumerate, exact_tree
from .models import load
from .samplers import METHODS, PAIRS, booked, quantum

REPEATS = 16
VOTES = tuple(range(8))
EVAL = tuple(range(8,16))
DEDICATED = EVAL[0]
FOCUS = ('acs','boost',8)
TARGETS = (.05,.1,.2)
BUFFER_COVERAGE = .65
LATENCY_N = 64


def seed_for(dataset,name,case,method,pairs,rep,split):
    # CRN hold across same-fit score scales and across pinned Kernel default/unregularized.
    name = 'boost' if name=='boost_probability' else name
    method = 'kernel' if method.startswith('kernel_') else method
    return key('attempt',dataset,name,case,method,pairs,rep,split)


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


class Study:
    def __init__(self,work,dataset,name):
        self.work,self.dataset,self.name=work,dataset,name
        self.score=load(work,dataset,name)
        self.frame=pd.read_parquet(work/f'{dataset}_data.parquet').set_index('id')
        self.assign=pd.read_parquet(work/f'{dataset}_assignments.parquet').set_index('id')
        self.info=read_json(work/f'{dataset}_data_manifest.json')
        fits=read_json(work/f'{dataset}_fits.json')
        self.scale=fits['boost']['probability_scale'] if name=='boost_probability' else fits[name]['analysis_scale']
        self.q=quantum(self.scale)
        self.b=self.rows(self.info['background_ids_in_order'])
        self.d=self.b.shape[1]

    def rows(self,ids):
        return self.score.encoder.fields_array(self.frame.loc[ids])

    def cohort(self, split, *, cal_n=None, acs_n=640):
        if split=='pilot': return self.info['pilot_ids_in_order']
        ids=list(self.assign.index[self.assign.split==split])
        if split=='cal' and cal_n is not None: ids=ids[:cal_n]
        if split=='test' and self.dataset=='acs': ids=ids[:acs_n]
        if split=='test' and self.name=='boost_probability':
            ids=sorted(ids,key=lambda i:(key(self.dataset,'test-scale',i),i))[:128]
        return ids

    def exact(self,x, *, offline=False):
        # German exact coordinates from grouped leaves; ACS from exhaustive actual scores.
        if self.dataset=='german': return exact_tree(self.score,x,self.b,cache=offline)
        val=Game(self.score,x,self.b).values(np.arange(1<<self.d))
        return exact_enumerate(val,self.d),val[0],val[-1],val if offline else None

    def calibration_game(self,x):
        # Exact coordinates are not needed or used for any calibration policy.
        return Game(self.score,x,self.b)


def matrix(include_probability=True):
    out=[('german','rf'),('german','boost'),('acs','rf'),('acs','boost'),('acs','mlp')]
    if include_probability: out.append(('acs','boost_probability'))
    return out


def schedules(name):
    if name=='boost_probability': return [(8,'antithetic')]
    return [(p,m) for p in PAIRS for m in METHODS]


def lock_identity(work):
    files = {}
    for suffix in ('data_manifest.json','assignments.parquet','fits.json'):
        for dataset in ('acs','german'):
            name=f'{dataset}_{suffix}';files[name]=digest(work/name)
    for dataset, model in matrix(False):
        name=f'{dataset}_{model}.joblib';files[name]=digest(work/name)
    return files


def check_lock(work,lock):
    if lock_identity(work)!=lock['input_hashes']:
        raise RuntimeError('Prepared assignments or fit artifacts differ from the development lock; reproduce a fresh lock on the regenerated fits.')
    source_root=Path(__file__).resolve().parent
    expected={p.stem:digest(p) for p in (source_root/f'{n}.py' for n in lock['estimator_sources'])}
    if expected!=lock['estimator_sources']:
        raise RuntimeError('Locked data/scorer/estimator protocol sources changed; validate a new development lock before calibration or test.')
