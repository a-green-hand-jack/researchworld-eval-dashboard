"""Dataset loading and the attribute-level featurizer.

Shapley players are the *original attributes* (d of them).  A categorical
attribute is one-hot expanded inside the featurizer, so a coalition always
keeps or replaces a whole attribute.
"""
import io
import os
import zipfile
import urllib.request

import numpy as np
import pandas as pd

DATA_DIR = os.environ.get("SHAPREL_DATA", "/hutian/data")
MAX_LEVELS = 20  # categorical levels kept per attribute; the rest become "other"


def _fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(url, path)
    return path


def load_german():
    p = _fetch("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip",
               f"{DATA_DIR}/german/german.zip")
    names = ["status_checking", "duration", "credit_history", "purpose", "credit_amount",
             "savings", "employment_since", "installment_rate", "personal_status", "other_debtors",
             "residence_since", "property", "age", "other_installment", "housing",
             "existing_credits", "job", "people_liable", "telephone", "foreign_worker"]
    with zipfile.ZipFile(p) as z:
        df = pd.read_csv(io.BytesIO(z.read("german.data")), sep=r"\s+", header=None, names=names + ["target"])
    y = (df.pop("target") == 2).astype(int).values  # 1 = bad credit
    cat = [c for c in names if not pd.api.types.is_numeric_dtype(df[c])]
    return df, y, cat


def load_pima():
    from sklearn.datasets import fetch_openml
    b = fetch_openml(data_id=37, as_frame=True, data_home=f"{DATA_DIR}/openml")
    df = b.data.copy()
    y = (b.target == "tested_positive").astype(int).values
    for c in ["plas", "pres", "skin", "insu", "mass"]:  # physiologically impossible zeros = missing
        df[c] = df[c].replace(0, np.nan)
    return df, y, []


def load_gmsc():
    p = _fetch("https://openml.org/datasets/0004/46929/dataset_46929.pq", f"{DATA_DIR}/gmsc/dataset_46929.pq")
    df = pd.read_parquet(p)
    y = df.pop("FinancialDistressNextTwoYears")
    y = (y.astype(str).isin(["1", "True", "true", "Yes"]) | (pd.to_numeric(y, errors="coerce") == 1)).astype(int).values
    return df.astype(float), y, []


def load_acs(state="CA", year="2018"):
    from folktables import ACSDataSource, ACSIncome
    src = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=f"{DATA_DIR}/acs")
    raw = src.get_data(states=[state], download=True)
    X, y, _ = ACSIncome.df_to_pandas(raw)
    y = y.values.ravel().astype(int)
    cat = ["COW", "SCHL", "MAR", "OCCP", "POBP", "RELP", "SEX", "RAC1P"]
    X = X.copy()
    for c in cat:
        X[c] = X[c].astype(int).astype(str)
    return X.reset_index(drop=True), y, cat


def load_acs_emp(state="CA", year="2018"):
    """ACSEmployment (d=16): the same ACS PUMS file as `acs`, a different prediction task."""
    from folktables import ACSDataSource, ACSEmployment
    src = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=f"{DATA_DIR}/acs")
    raw = src.get_data(states=[state], download=True)
    X, y, _ = ACSEmployment.df_to_pandas(raw)
    y = y.values.ravel().astype(int)
    cat = [c for c in X.columns if c != "AGEP"]
    X = X.copy()
    for c in cat:
        X[c] = X[c].astype(int).astype(str)
    return X.reset_index(drop=True), y, cat


def load_arrhythmia():
    p = _fetch("https://archive.ics.uci.edu/static/public/5/arrhythmia.zip", f"{DATA_DIR}/arrhythmia/arr.zip")
    with zipfile.ZipFile(p) as z:
        name = [n for n in z.namelist() if n.endswith("arrhythmia.data")][0]
        df = pd.read_csv(io.BytesIO(z.read(name)), header=None, na_values="?")
    y = (df.iloc[:, -1] != 1).astype(int).values  # 1 = any arrhythmia class
    X = df.iloc[:, :-1].copy()
    X.columns = [f"f{i}" for i in range(X.shape[1])]
    X = X.loc[:, X.nunique() > 1]
    return X, y, []


LOADERS = {"german": load_german, "pima": load_pima, "gmsc": load_gmsc, "acs": load_acs, "acs_emp": load_acs_emp,
           "arrhythmia": load_arrhythmia}


class Featurizer:
    """Maps raw attribute frames to attribute-coded arrays and to expanded model inputs."""

    def __init__(self, df, cat):
        self.cols = list(df.columns)
        self.cat = [c for c in self.cols if c in cat]
        self.levels, self.med, self.mu, self.sd, self.log = {}, {}, {}, {}, {}
        for c in self.cols:
            if c in self.cat:
                vc = df[c].astype(str).value_counts()
                self.levels[c] = list(vc.index[:MAX_LEVELS])
            else:
                x = df[c].astype(float)
                self.med[c] = float(x.median())
                x = x.fillna(self.med[c])
                # heavy right tails (skewness > 5, non-negative): log1p before standardising
                self.log[c] = bool(x.min() >= 0 and x.skew() > 5)
                if self.log[c]:
                    x = np.log1p(x)
                self.mu[c], self.sd[c] = float(x.mean()), float(x.std() or 1.0)
        self.widths = [len(self.levels[c]) + 1 if c in self.cat else 1 for c in self.cols]
        self.offsets = np.concatenate([[0], np.cumsum(self.widths)])
        self.p = int(self.offsets[-1])
        self.d = len(self.cols)

    def codes(self, df):
        """(n, d) float array: numeric value (imputed) or integer level code (last level = other)."""
        out = np.zeros((len(df), self.d))
        for j, c in enumerate(self.cols):
            if c in self.cat:
                lv = {v: i for i, v in enumerate(self.levels[c])}
                out[:, j] = df[c].astype(str).map(lambda v: lv.get(v, len(lv))).values
            else:
                out[:, j] = df[c].astype(float).fillna(self.med[c]).values
        return out

    def block(self, codes, j):
        """Expanded columns of attribute j for rows of `codes` (n, w_j)."""
        c = self.cols[j]
        if c in self.cat:
            return np.eye(self.widths[j], dtype=np.float32)[codes[:, j].astype(int)]
        x = np.log1p(codes[:, [j]]) if self.log[c] else codes[:, [j]]
        return ((x - self.mu[c]) / self.sd[c]).astype(np.float32)

    def expand(self, codes):
        return np.concatenate([self.block(codes, j) for j in range(self.d)], axis=1)


def load_task(name, seed=0, n_train_max=20000, n_pool=2000, test_frac=0.3):
    """Returns featurizer, train/test arrays.  Split is stratified and depends only on `seed`."""
    from sklearn.model_selection import train_test_split
    df, y, cat = LOADERS[name]()
    df = df.reset_index(drop=True)
    idx = np.arange(len(df))
    tr, te = train_test_split(idx, test_size=test_frac, random_state=seed, stratify=y)
    if len(tr) > n_train_max:
        tr = np.random.RandomState(seed).choice(tr, n_train_max, replace=False)
    if len(te) > n_pool:
        te = np.random.RandomState(seed + 1).choice(te, n_pool, replace=False)
    fz = Featurizer(df.iloc[tr], cat)
    return dict(fz=fz, Ctr=fz.codes(df.iloc[tr]), ytr=y[tr], Cte=fz.codes(df.iloc[te]), yte=y[te],
                names=fz.cols)
