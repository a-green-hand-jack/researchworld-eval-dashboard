"""Public tabular datasets -> (X float array, y, feature names, categorical column indices).
Raw files are fetched into DATA_DIR (default /hutian/data) by `python -m shapreli.data` and cached."""
import os
import urllib.request
import zipfile

import numpy as np
import pandas as pd

DATA_DIR = os.environ.get("SHAPRELI_DATA", "/hutian/data")
GERMAN_URL = "https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip"
ARR_URL = "https://archive.ics.uci.edu/static/public/5/arrhythmia.zip"


def _fetch(url, name):
    os.makedirs(DATA_DIR, exist_ok=True)
    out = os.path.join(DATA_DIR, name)
    if not os.path.exists(out):
        urllib.request.urlretrieve(url, out)
        with zipfile.ZipFile(out) as z:
            z.extractall(out[:-4])
    return out[:-4]


def load_pima():
    import openml
    d = openml.datasets.get_dataset(37, download_data=True)  # OpenML diabetes v1
    X, y, _, names = d.get_data(target=d.default_target_attribute)
    return X.to_numpy(float), (y == "tested_positive").to_numpy().astype(int), list(names), []


def load_german():
    p = os.path.join(_fetch(GERMAN_URL, "german.zip"), "german.data")
    df = pd.read_csv(p, sep=" ", header=None)
    names = [f"A{i}" for i in range(1, 21)]
    cat = [0, 2, 3, 5, 6, 8, 9, 11, 13, 14, 16, 18, 19]
    X = np.zeros((len(df), 20))
    for j in range(20):
        X[:, j] = pd.factorize(df[j])[0] if j in cat else df[j].to_numpy(float)
    return X, (df[20] == 2).to_numpy().astype(int), names, cat  # y=1: "bad" credit risk


def load_arrhythmia():
    p = os.path.join(_fetch(ARR_URL, "arr.zip"), "arrhythmia.data")
    df = pd.read_csv(p, header=None, na_values="?")
    y = (df[279] != 1).to_numpy().astype(int)  # 1 = any arrhythmia, 0 = normal (class 1)
    X = df.iloc[:, :279]
    X = X.fillna(X.median()).to_numpy(float)
    return X, y, [f"f{i}" for i in range(279)], []


def _acs(task, states=("CA",), year="2018", n=30000, seed=0):
    from folktables import ACSDataSource
    import folktables
    ds = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=os.path.join(DATA_DIR, "acs"))
    d = ds.get_data(states=list(states), download=True)
    X, y, _ = getattr(folktables, task).df_to_numpy(d)
    rng = np.random.default_rng(1234)  # fixed subsample of the population file (same for every seed)
    idx = rng.choice(len(X), size=min(n, len(X)), replace=False)
    names = list(getattr(folktables, task).features)
    catn = {"ACSIncome": ["COW", "MAR", "OCCP", "POBP", "RELP", "RAC1P"]}.get(task, None)
    cat = [i for i, nm in enumerate(names) if catn is None or nm in catn]
    if catn is None:  # all ACS employment / coverage features are coded; treat the multi-level ones as categorical
        multi = {"MAR", "MIL", "ESP", "MIG", "DREM", "RELP", "CIT", "ANC", "NATIVITY", "RAC1P", "ESR", "ST", "FER", "COW", "SCHL"}
        cat = [i for i, nm in enumerate(names) if nm in multi and nm not in ("SCHL",)]
    return X[idx].astype(float), y[idx].astype(int), names, cat


def load_acs_income():
    return _acs("ACSIncome")


def load_acs_employment():
    return _acs("ACSEmployment")


def load_acs_pubcov():
    return _acs("ACSPublicCoverage")


LOADERS = {"pima": load_pima, "german": load_german, "arrhythmia": load_arrhythmia,
           "acs_income": load_acs_income, "acs_employment": load_acs_employment, "acs_pubcov": load_acs_pubcov}


def load(name):
    return LOADERS[name]()


if __name__ == "__main__":
    for k in LOADERS:
        X, y, nm, cat = load(k)
        print(k, X.shape, "pos rate %.3f" % y.mean(), "n_cat", len(cat))
