"""Pinned input provenance and metadata-only row rosters."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlretrieve

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
COMMIT = '55faff496947789f94e6b5908c77cbc3e84f81ad'
URL = f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{COMMIT}/data/scores/'
OPEN = ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math')
HELM = ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu')
BUDGETS = (20, 50, 100)
DEV = ('gsm', 'legalbench', 'mmlu')
MASTER = 716039285


def seed(*parts):
    key = json.dumps((MASTER, *parts), separators=(',', ':'), ensure_ascii=True)
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], 'little')


def rng(*parts):
    return np.random.default_rng(seed(*parts))


def sha(path):
    return hashlib.file_digest(Path(path).open('rb'), 'sha256').hexdigest()


def check(path):
    checks = {b: a for a, b in map(str.split, (ROOT/'design/data.sha256').read_text().splitlines())}
    if sha(path) != checks[path.name]:
        raise ValueError(f'invalid immutable input digest: {path}')
    return path


def fetch(base):
    base.mkdir(parents=True, exist_ok=True)
    for bench in OPEN + HELM:
        for stem in ([bench, bench+'_models'] if bench in OPEN else [bench]):
            path = base / (stem+'.jbl')
            if not path.exists():
                temp = path.with_suffix('.part')
                urlretrieve(URL+path.name, temp)
                temp.replace(path)
            check(path)


def infer_open_groups(row):
    model = row.strip().casefold()
    model = 'openai-community/gpt2' if model == 'gpt2' else model
    publisher, sep, _ = model.partition('/')
    if not sep:
        publisher = 'bare:'+model
    return model, publisher


def roster(base, bench):
    if bench not in OPEN:
        # Shape comes from the fixed inventory, never from score-based eligibility.
        size = 79 if bench == 'legalbench' else 83
        return [dict(raw_row=i, model_id=f'{bench}:row:{i}', publisher=None, keep=True) for i in range(size)]
    side = joblib.load(check(base / (bench+'_models.jbl')))
    used = set()
    out = []
    for i, row in enumerate(side):
        model, publisher = infer_open_groups(row)
        out.append(dict(raw_row=i, raw_id=row, model_id=model, publisher=publisher, keep=model not in used))
        used.add(model)
    return out


def balanced(groups, nfold):
    """Greedy normalized squared-load balancing with stable ties and global groups."""
    groups = {g: np.asarray(v, float) for g,v in groups.items()}
    sizes = np.maximum(sum(groups.values()), 1)
    mass = {g: v/sizes for g,v in groups.items()}
    load = np.zeros((nfold, len(sizes)))
    result = {}
    for g in sorted(groups, key=lambda g: (-mass[g].sum(), -mass[g].max(), g)):
        m = mass[g]
        f = int(np.argmin(2*load@m))
        load[f] += m
        result[g] = f
    return result


def manifest(base):
    all_rows = {b: roster(base,b) for b in OPEN+HELM}
    groups = defaultdict(lambda: np.zeros(len(OPEN), int))
    for j, b in enumerate(OPEN):
        for r in all_rows[b]:
            if r['keep']:
                groups[r['publisher']][j] += 1
    pubfolds = balanced(groups, 5)
    canonical = sorted({r['model_id'] for b in OPEN for r in all_rows[b] if r['keep']})
    rand = rng('outer','row_openllm').permutation(len(canonical))
    rowfolds = {canonical[idx]: i % 5 for i,idx in enumerate(rand)}
    for b, rows in all_rows.items():
        if b in OPEN:
            for r in rows:
                r.update(publisher_openllm=pubfolds[r['publisher']], row_openllm=rowfolds[r['model_id']])
        else:
            for j, i in enumerate(rng('outer','helm',b).permutation(len(rows))):
                rows[i]['row_helm'] = j % 5
    return all_rows


def folds(rows, panel, fold):
    keep = [r for r in rows if r['keep']]
    train = [r for r in keep if r[panel] != fold]
    test = [r for r in keep if r[panel] == fold]
    group = 'publisher' if panel == 'publisher_openllm' else 'model_id'
    assert train and test and not ({r[group] for r in train} & {r[group] for r in test})
    return train, test


def inner_folds(source, panel, bench, fold, nfold=3):
    group_key = 'publisher' if panel == 'publisher_openllm' else 'model_id'
    groups = [r[group_key] for r in source]
    perm = rng('inner-groups', panel, bench, fold).permutation(len(set(groups)))
    tokens = dict(zip(sorted(set(groups)), perm, strict=True))
    mapping = balanced({f'{tokens[g]:08d}': [sz] for g, sz in Counter(groups).items()}, nfold)
    labs = np.array([mapping[f'{tokens[g]:08d}'] for g in groups])
    split = [(np.flatnonzero(labs != f), np.flatnonzero(labs == f)) for f in range(nfold)]
    assert all(len(a) > 1 and len(b) > 0 for a,b in split)
    return split


def load_base(base, bench):
    m = joblib.load(check(base / (bench+'.jbl')))
    # Read pinned serialization only; binary/schema properties are not model selection.
    if m.ndim != 2 or not np.all((m == 0) | (m == 1)):
        raise ValueError(f'nonbinary, missing or malformed: {bench}')
    return m.astype(np.uint8)


class Vault:
    """Prediction is passed only queried bits; full target access belongs to scoring."""
    def __init__(self, matrix, train, test):
        self._raw = matrix
        self._train = np.array([r['raw_row'] for r in train])
        self._test = np.array([r['raw_row'] for r in test])
        self._sealed = False

    def source(self):
        assert not self._sealed
        return self._raw[self._train]

    def queried(self, ids):
        ids = np.asarray(ids)
        assert not self._sealed and ids.ndim == 1 and len(np.unique(ids)) == len(ids)
        return self._raw[np.ix_(self._test, ids)]

    def score(self):
        assert not self._sealed
        self._sealed = True
        return self._raw[self._test].sum(axis=1, dtype=np.int64)
