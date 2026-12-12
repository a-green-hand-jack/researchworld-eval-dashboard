"""Dataset loaders. Each returns (X: float ndarray [n,d], y: {0,1}, names, cat_idx).

All features are numerically coded in the *original* feature space (categoricals ordinal-coded), so the
explanation player set is the original attributes (d = number of raw attributes)."""
import io, os, zipfile, numpy as np, pandas as pd

CACHE = os.environ.get("SHAPREL_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))


def _fetch(url, path):
    import requests
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = requests.get(url, timeout=300); r.raise_for_status()
        open(path, "wb").write(r.content)
    return path


def german():
    p = _fetch("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip", f"{CACHE}/german.zip")
    df = pd.read_csv(zipfile.ZipFile(p).open("german.data"), sep=" ", header=None)
    y = (df[20] == 2).astype(int).values  # 1 = bad credit
    X = df.drop(columns=20)
    cat = [c for c in X if not pd.api.types.is_numeric_dtype(X[c])]
    for c in cat:
        X[c] = X[c].astype("category").cat.codes
    names = [f"A{i+1}" for i in range(20)]
    return X.values.astype(float), y, names, [names.index(f"A{c+1}") for c in cat]


def openml(did, target=None):
    import openml as oml
    d = oml.datasets.get_dataset(did, download_data=True, download_qualities=False)
    X, y, cat, names = d.get_data(target=d.default_target_attribute)
    return X, y, cat, names


def pima():
    X, y, cat, names = openml(37)
    y = (y.astype(str) == "tested_positive").astype(int).values
    return X.values.astype(float), y, list(names), []


def gmsc():
    X, y, cat, names = openml(46929)
    X = X.apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median())
    y = np.asarray(y).astype(str)
    return X.values.astype(float), (y == "Yes").astype(int) if set(np.unique(y)) <= {"Yes", "No"} else y.astype(int), list(names), []


def acs(state="MI", year="2018"):
    from folktables import ACSDataSource, ACSIncome
    ds = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=f"{CACHE}/acs")
    raw = ds.get_data(states=[state], download=True)
    X, y, _ = ACSIncome.df_to_numpy(raw)
    return X.astype(float), y.astype(int), list(ACSIncome.features), [1, 2, 3, 4, 5, 6, 8, 9]


def acs_task(task, state="MI", year="2018"):
    """Other folktables tasks (native d = 16..19), constant columns (e.g. ST for a single state) dropped."""
    import folktables as ft
    t = getattr(ft, task)
    ds = ft.ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=f"{CACHE}/acs")
    raw = ds.get_data(states=[state], download=True)
    X, y, _ = t.df_to_numpy(raw)
    feats = list(t.features)
    keep = [j for j in range(X.shape[1]) if np.unique(X[:, j]).size > 1]
    numeric = {"AGEP", "PINCP", "WKHP", "JWMNP", "WAGP"}
    names = [feats[j] for j in keep]
    cat = [i for i, n in enumerate(names) if n not in numeric]
    return X[:, keep].astype(float), y.astype(int), names, cat


def arrhythmia():
    p = _fetch("https://archive.ics.uci.edu/static/public/5/arrhythmia.zip", f"{CACHE}/arrhythmia.zip")
    z = zipfile.ZipFile(p)
    df = pd.read_csv(z.open("arrhythmia.data"), header=None, na_values="?")
    y = (df[279] != 1).astype(int).values  # 1 = any arrhythmia class
    X = df.drop(columns=279)
    X = X.loc[:, X.nunique() > 1]
    X = X.fillna(X.median())
    return X.values.astype(float), y, [f"f{c}" for c in X.columns], []


LOADERS = dict(german=german, pima=pima, gmsc=gmsc, acs=acs, arrhythmia=arrhythmia,
               acspub=lambda: acs_task("ACSPublicCoverage"), acsemp=lambda: acs_task("ACSEmployment"))


def load(name):
    """`name@d` = nested random feature subset of size d (fixed permutation, seed 0) of dataset `name`."""
    if "@" in name:
        base, d = name.split("@"); X, y, names, cat = load(base); d = int(d)
        perm = np.random.default_rng(0).permutation(X.shape[1])[:d]; perm = np.sort(perm)
        return X[:, perm], y, [names[j] for j in perm], [list(perm).index(c) for c in cat if c in perm]
    return _load(name)


def _load(name):
    """Cached as npz under CACHE so that compute jobs (no network) can read it."""
    p = f"{CACHE}/{name}.npz"
    if os.path.exists(p):
        z = np.load(p, allow_pickle=True)
        return z["X"], z["y"], list(z["names"]), list(z["cat"])
    X, y, names, cat = LOADERS[name]()
    np.savez(p, X=X, y=y, names=np.array(names), cat=np.array(cat, int))
    return X, y, names, list(cat)
