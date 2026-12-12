"""Dataset loaders. Every loader returns (X float ndarray, y 0/1, feature_names, categorical_mask).
Categorical columns are ordinal-coded integers; models that need one-hot do it inside their pipeline,
so the explained feature space is always the raw columns."""
import os, io, zipfile, urllib.request
import numpy as np, pandas as pd

DATA_DIR = os.environ.get("SHAPREL_DATA", os.path.join(os.path.dirname(__file__), "..", "data"))
os.makedirs(DATA_DIR, exist_ok=True)

def _fetch(url, fname):
    p = os.path.join(DATA_DIR, fname)
    if not os.path.exists(p):
        urllib.request.urlretrieve(url, p)
    return p

def german():
    p = _fetch("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip", "german.zip")
    with zipfile.ZipFile(p) as z:
        df = pd.read_csv(z.open("german.data"), sep=" ", header=None)
    names = ["status", "duration", "history", "purpose", "amount", "savings", "employment", "rate", "personal",
             "debtors", "residence", "property", "age", "plans", "housing", "credits", "job", "liable", "phone", "foreign"]
    cat = np.array([c in (0, 2, 3, 5, 6, 8, 9, 11, 13, 14, 16, 18, 19) for c in range(20)])
    X = np.zeros((len(df), 20))
    for j in range(20):
        X[:, j] = pd.factorize(df[j].astype(str), sort=True)[0] if cat[j] else df[j].values
    y = (df[20].values == 2).astype(int)  # 1 = bad credit
    return X, y, names, cat

def pima():
    import openml
    d = openml.datasets.get_dataset(37, download_data=True, download_qualities=False, download_features_meta_data=False)
    X, y, _, names = d.get_data(target=d.default_target_attribute)
    return X.values.astype(float), (y.values == "tested_positive").astype(int), list(names), np.zeros(X.shape[1], bool)

def _acs(task_name, state="CA", year="2018", n_max=30000, seed=0):
    import folktables
    from folktables import ACSDataSource
    task = getattr(folktables, task_name)
    src = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=DATA_DIR)
    df = src.get_data(states=[state], download=True)
    X, y, _ = task.df_to_numpy(df)
    rng = np.random.RandomState(seed)
    idx = rng.permutation(len(X))[:n_max]
    names = list(task.features)
    numeric = {"AGEP", "SCHL", "WKHP", "JWMNP", "PINCP"}
    cat = np.array([n not in numeric for n in names])
    X = X[idx].astype(float)
    for j in np.where(cat)[0]:          # ordinal recode of categorical codes to 0..K-1 (sorted by code)
        X[:, j] = pd.factorize(X[:, j], sort=True)[0]
    keep = X.std(0) > 0                      # single-state sample: e.g. ST is constant in PublicCoverage -> not a player
    return X[:, keep], y[idx].astype(int), [n for n, kp in zip(names, keep) if kp], cat[keep]

def acs(): return _acs("ACSIncome")               # d=10
def acsemp(): return _acs("ACSEmployment")        # d=16
def acspc(): return _acs("ACSPublicCoverage")     # d=18 (19 minus the constant ST)

def gmsc():
    import openml
    d = openml.datasets.get_dataset(46929, download_data=True, download_qualities=False, download_features_meta_data=False)
    X, y, _, names = d.get_data(target=d.default_target_attribute)
    X = X.astype(float)
    X = X.fillna(X.median())
    yv = pd.factorize(y.astype(str), sort=True)[0]
    return X.values, yv.astype(int), list(names), np.zeros(X.shape[1], bool)

def arrhythmia():
    p = _fetch("https://archive.ics.uci.edu/static/public/5/arrhythmia.zip", "arr.zip")
    with zipfile.ZipFile(p) as z:
        nm = [n for n in z.namelist() if n.endswith("arrhythmia.data")][0]
        df = pd.read_csv(z.open(nm), header=None, na_values="?")
    df = df.fillna(df.median())
    y = (df.iloc[:, -1].values != 1).astype(int)  # normal vs arrhythmia
    X = df.iloc[:, :-1].values.astype(float)
    keep = X.std(0) > 0
    return X[:, keep], y, [f"f{i}" for i in np.where(keep)[0]], np.zeros(keep.sum(), bool)

LOADERS = dict(german=german, pima=pima, acs=acs, acsemp=acsemp, acspc=acspc, gmsc=gmsc, arrhythmia=arrhythmia)
def load(name):
    """name or name@D: a fixed random subset of D attributes (subset seed from the name) for the d-curve, so that d is varied
    within one dataset. The model is retrained on the subset; the explained players are the D kept attributes."""
    base, _, dd = name.partition("@")
    X, y, names, cat = LOADERS[base]()
    if dd and int(dd) < X.shape[1]:
        import zlib
        keep = np.sort(np.random.RandomState(zlib.crc32(name.encode()) % (2**31 - 1)).permutation(X.shape[1])[:int(dd)])
        X, names, cat = X[:, keep], [names[j] for j in keep], cat[keep]
    return X, y, names, cat
