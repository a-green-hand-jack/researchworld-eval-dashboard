"""Datasets: raw attributes, integer-coded categoricals, fixed seeds and splits.

Every dataset is returned as a dict with
  X: float64 (n, d) raw-attribute matrix (categoricals integer-coded 0..L-1, numerics as is,
     NaN allowed only in gmsc)
  y: int (n,) binary label (1 = positive class as defined per dataset)
  names, cat (bool mask, d), levels (list of level counts or None)
"""
import os
import numpy as np
import pandas as pd

RAW = os.environ.get("SHAPSTAB_RAW", "/hutian/data/raw")

GERMAN_COLS = [
    ("status", 1), ("duration", 0), ("credit_history", 1), ("purpose", 1), ("credit_amount", 0),
    ("savings", 1), ("employment_since", 1), ("installment_rate", 0), ("personal_status_sex", 1),
    ("other_debtors", 1), ("residence_since", 0), ("property", 1), ("age", 0), ("other_installment", 1),
    ("housing", 1), ("existing_credits", 0), ("job", 1), ("liable_people", 0), ("telephone", 1),
    ("foreign_worker", 1)]


def _encode_cat(df, cols):
    out = {}
    for c in cols:
        codes, uniques = pd.factorize(df[c], sort=True)
        out[c] = codes.astype(float)
    return out


def load_german():
    df = pd.read_csv(f"{RAW}/german/german.data", sep=" ", header=None)
    names = [n for n, _ in GERMAN_COLS]
    df.columns = names + ["target"]
    cat = np.array([c for _, c in GERMAN_COLS], bool)
    X = np.zeros((len(df), len(names)))
    for j, (n, c) in enumerate(GERMAN_COLS):
        X[:, j] = pd.factorize(df[n], sort=True)[0] if c else df[n].astype(float).values
    y = (df["target"].values == 2).astype(int)  # 1 = bad credit risk (UCI coding 2)
    levels = [int(X[:, j].max()) + 1 if cat[j] else None for j in range(len(names))]
    return dict(X=X, y=y, names=names, cat=cat, levels=levels, name="german")


def load_pima():
    df = pd.read_csv(f"{RAW}/pima_openml37.csv")
    y = (df["class"].values == "tested_positive").astype(int)
    X = df.drop(columns=["class"])
    return dict(X=X.values.astype(float), y=y, names=list(X.columns),
                cat=np.zeros(X.shape[1], bool), levels=[None] * X.shape[1], name="pima")


ACS_CAT = ["COW", "MAR", "OCCP", "POBP", "RELP", "SEX", "RAC1P"]


def load_acs(state="CA", year="2018"):
    from folktables import ACSDataSource, ACSIncome
    ds = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=f"{RAW}/acs")
    d = ds.get_data(states=[state], download=True)
    X, y, _ = ACSIncome.df_to_pandas(d)
    names = list(X.columns)
    cat = np.array([n in ACS_CAT for n in names])
    A = np.zeros(X.shape)
    for j, n in enumerate(names):
        A[:, j] = pd.factorize(X[n], sort=True)[0] if cat[j] else X[n].values.astype(float)
    levels = [int(A[:, j].max()) + 1 if cat[j] else None for j in range(len(names))]
    return dict(X=A, y=y.values.ravel().astype(int), names=names, cat=cat, levels=levels, name="acs")


def load_gmsc():
    df = pd.read_csv(f"{RAW}/gmsc_openml46929.csv")  # not obtainable in this environment (OpenML 404)
    y = pd.factorize(df.iloc[:, -1].astype(str), sort=True)[0]
    X = df.iloc[:, :-1]
    return dict(X=X.values.astype(float), y=y.astype(int), names=list(X.columns),
                cat=np.zeros(X.shape[1], bool), levels=[None] * X.shape[1], name="gmsc")


def load_german_sub(d):
    """German credit restricted to the first d attributes of a fixed random permutation of the 20 (rng 5000); DESIGN 7.3 d axis."""
    ds = load_german()
    keep = np.sort(np.random.default_rng(5000).permutation(20)[:d])
    return dict(X=ds["X"][:, keep], y=ds["y"], names=[ds["names"][j] for j in keep], cat=ds["cat"][keep],
                levels=[ds["levels"][j] for j in keep], name=f"german{d}")


LOADERS = dict(german=load_german, german10=lambda: load_german_sub(10), german14=lambda: load_german_sub(14),
               german17=lambda: load_german_sub(17), pima=load_pima, acs=load_acs, gmsc=load_gmsc)


def load(name, seed=0, n_train=None, n_test_pool=None):
    """Load dataset and split (fixed by seed). Large sets are subsampled before splitting."""
    ds = LOADERS[name]()
    n = len(ds["y"])
    rng = np.random.default_rng(1000 + seed)
    perm = rng.permutation(n)
    if name.startswith("german") or name == "pima":
        n_tr = int(0.7 * n)
    else:
        n_tr = n_train or 20000
    tr, te = perm[:n_tr], perm[n_tr:]
    if n_test_pool:
        te = te[:n_test_pool]
    ds.update(Xtr=ds["X"][tr], ytr=ds["y"][tr], Xte=ds["X"][te], yte=ds["y"][te], tr_idx=tr, te_idx=te)
    return ds
