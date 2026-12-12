"""Pinned data, group encoder and frozen scikit-learn classifiers."""
import argparse
import hashlib
import json
import pickle
import time
import urllib.request
import warnings
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from folktables import ACSIncome
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

MASTER = 498021
SOURCES = {
    'german.zip': ('https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip', 'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'csv_pca.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2018/1-Year/csv_pca.zip', '6194ade52892ddb0e41903f7d3b49399842f08eeebd42e6b19ee8e417affbf79'),
}
GERMAN = 'checking duration credit_history purpose amount savings employment installment_rate personal_status other_debtors residence property age other_installment_plans housing existing_credits job dependents telephone foreign_worker'.split()
NAMES = {'german': GERMAN, 'acs': list(ACSIncome.features)}
NUM = {'german': (1, 4, 7, 10, 12, 15, 17), 'acs': (0, 2, 7)}
MODELS = {'german': ('rf', 'gb'), 'acs': ('rf', 'gb', 'mlp')}
DATA_ID = {'german': 1, 'acs': 2}
MODEL_ID = {'rf': 1, 'gb': 2, 'mlp': 3}


def rng(*coords):
    return np.random.default_rng(np.random.SeedSequence((MASTER, *coords)))


def seed(*coords):
    return int(rng(*coords).integers(2**32, dtype=np.uint32))


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def dump(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n')


def acquire(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        dest = root / name
        if not dest.exists():
            with urllib.request.urlopen(url, timeout=90) as src, open(dest.with_suffix('.part'), 'wb') as out:
                while chunk := src.read(1 << 20):
                    out.write(chunk)
            dest.with_suffix('.part').replace(dest)
        if digest(dest) != expected:
            raise ValueError(f'Fingerprint mismatch: {dest}')


def load_raw(root, dataset):
    """Return features and target; row ID is zero-based offset after task filter."""
    name = 'german.zip' if dataset == 'german' else 'csv_pca.zip'
    if digest(root / name) != SOURCES[name][1]:
        raise ValueError(f'Fingerprint mismatch: {name}')
    with ZipFile(root / name) as archive:
        if dataset == 'german':
            rows = archive.read('german.data').decode().splitlines()
            arr = np.array([[int(v.removeprefix('A')) for v in row.split()] for row in rows], dtype='float64')
            return arr[:, :-1], (arr[:, -1] == 2).astype(np.int8), len(arr)
        with archive.open('psam_p06.csv') as f:
            raw = pd.read_csv(f, usecols=[*ACSIncome.features, 'PINCP', 'PWGTP'])
        x, y, _ = ACSIncome.df_to_numpy(raw)
        return x.astype('float64'), y.astype(np.int8), len(raw)


class Encoder:
    """Group-separable deterministic transform; encode-then-mask = mask-then-encode."""
    def __init__(self, x, numeric):
        self.blocks = []
        groups = []
        for j, col in enumerate(x.T):
            values = col[np.isfinite(col)]
            if j in numeric:
                median = np.median(values) if len(values) else 0.
                filled = np.where(np.isfinite(col), col, median)
                self.blocks.append(('num', float(median), float(filled.mean()), float(filled.std() or 1.)))
                groups.append(j)
            else:
                codes, counts = np.unique(values, return_counts=True)
                kept = np.sort(codes[np.lexsort((codes, -counts))[:31]])
                self.blocks.append(('cat', kept))
                groups.extend([j] * (len(kept) + 1))
        self.groups = np.array(groups, dtype=np.int32)

    def transform(self, x, dtype=np.float64):
        x = np.atleast_2d(x)
        result = np.zeros((len(x), len(self.groups)), dtype=dtype)
        start = 0
        rows = np.arange(len(x))
        for j, block in enumerate(self.blocks):
            col = x[:, j]
            if block[0] == 'num':
                _, median, mean, scale = block
                result[:, start] = (np.where(np.isfinite(col), col, median) - mean) / scale
                start += 1
            else:
                codes = block[1]
                ix = np.searchsorted(codes, col)
                if len(codes):
                    ix = np.where(col == codes[np.minimum(ix, len(codes) - 1)], ix, len(codes))
                result[rows, start + ix] = 1
                start += len(codes) + 1
        return result


def load(prepared, dataset, model):
    with open(Path(prepared) / f'{dataset}-{model}.pkl', 'rb') as f:
        return pickle.load(f)


def model_key(dataset, name):
    return DATA_ID[dataset], MODEL_ID[name]


def make_model(dataset, name):
    s = seed(3, *model_key(dataset, name))
    if name == 'rf':
        return RandomForestClassifier(n_estimators=100, max_depth=8, min_samples_leaf=5, n_jobs=1, random_state=s)
    if name == 'gb':
        return GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=.08, min_samples_leaf=5, random_state=s)
    return MLPClassifier(hidden_layer_sizes=(48, 24), activation='relu', solver='adam', batch_size=256,
                         early_stopping=True, n_iter_no_change=10, validation_fraction=.1, max_iter=100, random_state=s)


def metrics(y, p):
    return {'n': len(y), 'positive_n': int(y.sum()), 'roc_auc': float(roc_auc_score(y, p)),
            'accuracy': float(accuracy_score(y, p > .5)), 'average_precision': float(average_precision_score(y, p)),
            'brier': float(brier_score_loss(y, p)), 'log_loss': float(log_loss(y, p))}


def prepare(root, prepared, dataset):
    start, cpu = time.perf_counter(), time.process_time()
    x, y, n_source = load_raw(root, dataset)
    did = DATA_ID[dataset]
    remain, test = train_test_split(np.arange(len(y)), test_size=.25, random_state=seed(1, did, 0), stratify=y)
    train, cal = train_test_split(remain, test_size=2 / 15, random_state=seed(1, did, 1), stratify=y[remain])
    bg, bg2 = rng(2, did).choice(train, 32, replace=False).reshape(2, 16)
    audit = rng(4, did).choice(test, size=250, replace=False)
    scope = rng(5, did).choice(audit, size=64, replace=False)
    timing = rng(6, did).choice(test, size=80, replace=False)
    encoder = Encoder(x[train], NUM[dataset])
    manifest = {'dataset': dataset, 'raw_source_n': n_source, 'eligible_n': len(y), 'features': NAMES[dataset],
                'encoded_width': len(encoder.groups), 'group_widths': np.bincount(encoder.groups).tolist(),
                'background': bg.tolist(), 'background2': bg2.tolist(), 'audit': audit.tolist(),
                'scope': scope.tolist(), 'timing': timing.tolist(), 'models': {}}
    prepared.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(prepared / f'{dataset}-frames.npz', x=x, y=y, train=train, cal=cal, test=test)
    for name in MODELS[dataset]:
        model = make_model(dataset, name)
        dtype = np.float64 if name == 'mlp' else np.float32
        t, c = time.perf_counter(), time.process_time()
        with warnings.catch_warnings(record=True) as warned:
            warnings.simplefilter('always')
            model.fit(encoder.transform(x[train], dtype), y[train])
        info = {'seed': seed(3, *model_key(dataset, name)), 'fit_wall_s': time.perf_counter() - t,
                'fit_cpu_s': time.process_time() - c, 'warnings': [str(w.message) for w in warned],
                'iterations': int(getattr(model, 'n_iter_', model.n_estimators if name != 'mlp' else 0))}
        # Prediction benchmark only; never used to tune a fit, threshold or explanation.
        for key, ids in [('train', train), ('cal', cal), ('test', test)]:
            info[key] = metrics(y[ids], model.predict_proba(encoder.transform(x[ids], dtype))[:, 1])
        manifest['models'][name] = info
        with open(prepared / f'{dataset}-{name}.pkl', 'wb') as f:
            pickle.dump((encoder, model, x[bg], x[bg2]), f, protocol=5)
        print(dataset, name, 'fit seconds', round(info['fit_wall_s'], 2), 'warnings', info['warnings'], flush=True)
    manifest['prepare_wall_s'] = time.perf_counter() - start
    manifest['prepare_cpu_s'] = time.process_time() - cpu
    dump(manifest, prepared / f'{dataset}-manifest.json')


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('command', choices=['download', 'prepare'])
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--prepared', type=Path, default=Path('work'))
    p.add_argument('--dataset', choices=NAMES)
    a = p.parse_args()
    if a.command == 'download':
        acquire(a.data)
    else:
        with threadpool_limits(1):
            for ds in ([a.dataset] if a.dataset else NAMES):
                prepare(a.data, a.prepared, ds)

