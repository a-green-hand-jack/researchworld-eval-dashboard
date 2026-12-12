"""Immutable public inputs and case splits. Nothing downloaded by the experiment itself."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request
import zipfile

from folktables import ACSIncome
import numpy as np
import pandas as pd
from scipy.io import arff

ACS_URL = 'https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/'
SOURCES = {
    'german': ('german.zip', 'https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip',
               'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'acs_ca': ('acs_ca.zip', ACS_URL+'csv_pca.zip',
               'fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882'),
    'acs_tx': ('acs_tx.zip', ACS_URL+'csv_ptx.zip',
               '42ad7127988234d7dd30c23df8ada371b2135b5db912d2e634a6f901477afe63'),
    'diabetes': ('diabetes.arff', 'https://www.openml.org/data/v1/download/37/diabetes.arff',
                 '4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40'),
}
DATA_SEED = {'german': 5532, 'acs_ca': 5533, 'acs_tx': 5534, 'diabetes': 5535}
GERMAN_COLS = ('checking_status duration credit_history purpose amount savings employment '
               'installment_rate personal_status_sex other_debtors residence_since property '
               'age installment_plans housing existing_credits job dependents telephone foreign_worker').split()
GERMAN_CAT = [0, 2, 3, 5, 6, 8, 9, 11, 13, 14, 16, 18, 19]


def verified(root, name, download=False):
    fn, url, expected = SOURCES[name]
    path = root / fn
    if download and not path.exists():
        root.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.part')
        req = urllib.request.Request(url, headers={'User-Agent': 'Tabular-SHAP-audit/1.0'})
        with urllib.request.urlopen(req, timeout=120) as r, tmp.open('wb') as f:
            shutil.copyfileobj(r, f)
        tmp.replace(path)
    with path.open('rb') as f:
        got = hashlib.file_digest(f, 'sha256').hexdigest()
    if got != expected:
        raise ValueError(f'{path}: SHA256 {got}, expected {expected} ({url})')
    return path


def load(root, name):
    path = verified(root, name)
    category_map = {}
    if name == 'german':
        with zipfile.ZipFile(path) as z, z.open('german.data') as f:
            x = pd.read_csv(f, sep=r'\s+', header=None, names=GERMAN_COLS+['label'])
        y = x.pop('label').to_numpy() == 2  # bad credit
        cat = GERMAN_CAT
        for j in cat:
            col = x.columns[j]
            levels = sorted(x[col].unique())  # deterministic index for raw symbolic values
            category_map[col] = levels
            x[col] = x[col].map(dict(zip(levels, range(len(levels)))))
    elif name == 'diabetes':
        with path.open() as f:
            a, _ = arff.loadarff(f)
        x = pd.DataFrame(a)
        y = x.pop('class').to_numpy() == b'tested_positive'
        cat = []  # retain source zeros; no imputation
    else:
        member = {'acs_ca': 'psam_p06.csv', 'acs_tx': 'psam_p48.csv'}[name]
        # 2024 PUMS uses RELSHIPP (relationship to reference person),
        # replacing legacy RELP. These codes are nominal, not legacy values.
        cols = ['RELSHIPP' if name == 'RELP' else name for name in ACSIncome.features]
        with zipfile.ZipFile(path) as z, z.open(member) as f:
            raw = pd.read_csv(f, usecols=cols + ['PINCP', 'PWGTP'])
        x, y, _ = ACSIncome.df_to_pandas(raw.rename(columns={'RELSHIPP':'RELP'}))
        x = x.rename(columns={'RELP':'RELSHIPP'})
        y = y.to_numpy().ravel()
        cat = [j for j, c in enumerate(x.columns) if c not in {'AGEP', 'WKHP'}]
    row_id = x.index.to_numpy(dtype=np.int64)
    names = x.columns.tolist()
    x = x.to_numpy(dtype=np.float32)
    assert np.isfinite(x).all() and 0 < y.sum() < len(y)
    return x, y.astype(np.int8), row_id, names, cat, category_map


def split(n, name):
    """All random samples without replacement within each split or background."""
    p = np.random.default_rng(DATA_SEED[name]).permutation(n)
    ntrain, nval, ncal, ntest = {'german': (600, 100, 100, 200),
                                'diabetes': (400, 60, 108, 200),
                                'acs_ca': (40_000, 5_000, 200, 400),
                                'acs_tx': (40_000, 5_000, 200, 400)}[name]
    train, val, cal, test, _ = np.split(p, np.cumsum([ntrain, nval, ncal, ntest]))
    bg = np.array([np.random.default_rng(DATA_SEED[name] + 400 + k).choice(train, 32, replace=False)
                   for k in range(4)])
    return train, val, cal, test, bg


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', type=Path, default=Path('data'))
    ap.add_argument('--sets', nargs='+', default=list(SOURCES), choices=list(SOURCES))
    args = ap.parse_args()
    for ds in args.sets:
        print(verified(args.data, ds, download=True), flush=True)
        x, y, row, names, cat, _ = load(args.data, ds)
        tr, va, cal, te, b = split(len(x), ds)
        print(json.dumps({'dataset': ds, 'n': len(y), 'positive': int(y.sum()), 'features': names,
                          'splits': [len(part) for part in (tr, va, cal, te)],
                          'matching_bg_active_q50': float(np.median((x[te,None,:] != x[b[0],:]).sum(-1)))}))
