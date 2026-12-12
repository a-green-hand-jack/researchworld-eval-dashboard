"""Versioned data acquisition and frozen grouped predictors."""
import hashlib
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

import numpy as np
import pandas as pd
from folktables import ACSIncome
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.compose import ColumnTransformer

FILES = {
    'german.zip': ('https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip',
                   'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'acs_wy_2024.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pwy.zip',
                        'abaa0963ea732336b84546ba7efb4a922e37c89ca8d04a35a673f7865b589132'),
    'pima.arff': ('https://api.openml.org/data/v1/download/37',
                  '4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40'),
}
DATA = ('german', 'acs', 'pima')
MODELS = ('logistic', 'forest')
KEY = 41037
BG = 16


def get_files(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = root / name
        if not path.exists():
            tmp = root / (name + '.part')
            urlretrieve(url, tmp)
            if hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
                raise ValueError(f'Unexpected source bytes: {url}')
            tmp.replace(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Hash mismatch: {path}')


def load(root, name):
    if name == 'german':
        with ZipFile(root / 'german.zip') as z, z.open('german.data') as f:
            df = pd.read_csv(f, sep=r'\s+', header=None)
        features = ('checking duration history purpose amount savings employment installment '
                    'personal_status other_debt residence property age other_installment housing '
                    'existing_credits job dependents telephone foreign_worker').split()
        cols = [1, 4, 7, 10, 12, 15, 17]
        y = df[20].to_numpy() == 1
        x = df.iloc[:, :20]
        ids = df.index.to_numpy()
    elif name == 'acs':
        # 2024 schema uses RELSHIPP; preserve its nominal levels rather than
        # pretending the legacy RELP codebook is identical. Alias only for the API.
        source_cols = ['RELSHIPP' if k == 'RELP' else k for k in ACSIncome.features]
        with ZipFile(root / 'acs_wy_2024.zip') as z, z.open('psam_p56.csv') as f:
            df = pd.read_csv(f, usecols=source_cols + ['PINCP', 'PWGTP']).rename(columns={'RELSHIPP': 'RELP'})
        filtered = ACSIncome._preprocess(df)
        vals, y, _ = ACSIncome.df_to_numpy(df)
        features = source_cols
        x = pd.DataFrame(vals)
        cols = [0, 2, 7]
        ids = filtered.index.to_numpy()
    elif name == 'pima':
        from io import StringIO
        raw = (root / 'pima.arff').read_bytes().decode('latin-1')
        df = pd.read_csv(StringIO(raw.split('@data', 1)[1]), header=None, comment='%')
        y = df[8].to_numpy() == 'tested_positive'
        assert set(df[8]) == {'tested_positive', 'tested_negative'}
        x = df.iloc[:, :8]
        cols = list(range(8))
        features = 'preg plas pres skin insu mass pedi age'.split()
        ids = df.index.to_numpy()
    else:
        raise ValueError(name)
    x.columns = features
    cats = [i for i in range(x.shape[1]) if i not in cols]
    assert not x.isna().any().any() and len(y) == len(ids)
    return x, np.asarray(y, dtype=int), ids, cols, cats


def setup(root, dat):
    d = DATA.index(dat)
    x, y, ids, cols, cats = load(root, dat)
    train, test = train_test_split(np.arange(len(y)), stratify=y, test_size=.25, random_state=KEY + d)
    perm = np.random.default_rng([KEY, d, 1]).permutation(test)
    bg = np.random.default_rng([KEY, d, 2]).choice(train, BG, replace=False)
    # Group-index coding: training-only lexicographic/numeric category levels, -1 unknown.
    xx = x.to_numpy().copy()
    if cats:
        enc = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
        enc.fit(x.iloc[train, cats])
        xx[:, cats] = enc.transform(x.iloc[:, cats])
    xx = np.asarray(xx, dtype=np.float64)
    return xx, y, ids, cols, cats, train, test, perm, bg, list(x.columns)


class LogitPredictor:
    def __init__(self, X, y, cols, cats):
        self.trans = ColumnTransformer([('numeric', StandardScaler(), cols),
                                        ('category', OneHotEncoder(handle_unknown='ignore'), cats)])
        self.model = LogisticRegression(C=1, max_iter=2000, tol=1e-8)
        self.model.fit(self.trans.fit_transform(X), y)
        self.cols, self.cats = cols, cats
        self.coef = self.model.coef_[0]
        self.intercept = self.model.intercept_[0]
        self.verify(X[:150])

    def contributions(self, X):
        vals = np.zeros(X.shape, dtype=float)
        cols, cats = self.cols, self.cats
        vals[:, cols] = self.trans.named_transformers_['numeric'].transform(X[:, cols]) * self.coef[:len(cols)]
        if cats:
            off = len(cols)
            for j, cat in zip(cats, self.trans.named_transformers_['category'].categories_):
                np.testing.assert_array_equal(cat, np.arange(len(cat)))
                idx = X[:, j].astype(int)
                ok = idx >= 0
                vals[ok, j] = self.coef[off + idx[ok]]
                off += len(cat)
        return vals

    def predict_proba(self, X):
        return expit(self.contributions(X).sum(axis=1) + self.intercept)

    def verify(self, X):
        target = self.model.predict_proba(self.trans.transform(X))[:, 1]
        np.testing.assert_allclose(self.predict_proba(X), target, rtol=0, atol=1e-13)


def fit(dat, mod, xx, y, cols, cats, train):
    if mod == 'logistic':
        return LogitPredictor(xx[train], y[train], cols, cats)
    return RandomForestClassifier(n_estimators=48, max_depth=5, min_samples_leaf=5,
                                  max_features='sqrt', random_state=KEY + DATA.index(dat), n_jobs=1
                                  ).fit(xx[train], y[train])


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    args = p.parse_args()
    get_files(args.raw)
    for name in DATA:
        x, y, _, _, _ = load(args.raw, name)
        print(name, x.shape, float(y.mean()))
