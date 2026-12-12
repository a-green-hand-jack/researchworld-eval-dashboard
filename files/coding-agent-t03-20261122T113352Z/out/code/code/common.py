"""Shared utilities: dataset loading, model construction, prediction wrappers.

All datasets are returned as a purely numeric matrix X (categoricals as integer codes), binary label y
(1 = "adverse/positive" class as defined per dataset), feature names and the list of categorical column indices.
Explanations are always computed on these raw columns (the "players" of the Shapley game are the raw attributes);
one-hot encoding for LR/MLP happens *inside* the model pipeline.
"""
import os
import numpy as np
import pandas as pd

ROOT = os.environ.get("SHAPREL_ROOT", "/work")
DATA = os.path.join(ROOT, "data")
RES = os.path.join(ROOT, "results")

DATASETS = ["german", "pima", "gmsc", "acs_income", "acs_pubcov", "arrhythmia"]
MODELS = ["lr", "rf", "xgb", "mlp"]


def _german():
    p = os.path.join(DATA, "raw", "german", "german.data")
    df = pd.read_csv(p, sep=" ", header=None)
    names = ["status", "duration", "history", "purpose", "amount", "savings", "employment", "rate",
             "personal", "debtors", "residence", "property", "age", "other_plans", "housing", "n_credits",
             "job", "n_liable", "telephone", "foreign"]
    y = (df.iloc[:, 20].values == 2).astype(int)  # 1 = bad credit risk
    X = df.iloc[:, :20].copy()
    X.columns = names
    cat = [i for i, c in enumerate(X.columns) if not pd.api.types.is_numeric_dtype(X[c])]
    for i in cat:
        X[X.columns[i]] = pd.Categorical(X[X.columns[i]]).codes
    return X.astype(float).values, y, names, cat


def _pima():
    df = pd.read_csv(os.path.join(DATA, "pima.csv"))
    y = (df["class"].astype(str) == "tested_positive").astype(int).values
    X = df.drop(columns=["class"])
    return X.astype(float).values, y, list(X.columns), []


def _gmsc():
    df = pd.read_csv(os.path.join(DATA, "gmsc.csv"))
    y = (df["FinancialDistressNextTwoYears"].astype(str) == "Yes").astype(int).values
    X = df.drop(columns=["FinancialDistressNextTwoYears"])
    X = X.apply(pd.to_numeric, errors="coerce")
    return X.values.astype(float), y, list(X.columns), []


def _acs(task):
    from folktables import ACSDataSource, ACSIncome, ACSPublicCoverage
    src = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=os.path.join(DATA, "acs"))
    df = src.get_data(states=["CA"], download=False)
    T = {"income": ACSIncome, "pubcov": ACSPublicCoverage}[task]
    X, y, _ = T.df_to_numpy(df)
    names = list(T.features)
    catnames = {"income": ["COW", "MAR", "OCCP", "POBP", "RELP", "SEX", "RAC1P"],
                "pubcov": ["MAR", "SEX", "DIS", "ESP", "CIT", "MIG", "MIL", "ANC", "NATIVITY", "DEAR", "DEYE",
                           "DREM", "ESR", "ST", "FER", "RAC1P"]}[task]
    cat = [i for i, n in enumerate(names) if n in catnames]
    rng = np.random.RandomState(0)
    idx = rng.permutation(len(X))[:40000]  # fixed 40k subsample of the CA-2018 records
    return X[idx].astype(float), y[idx].astype(int), names, cat


def _arrhythmia():
    df = pd.read_csv(os.path.join(DATA, "raw", "arrhythmia", "arrhythmia.data"), header=None, na_values="?")
    y = (df.iloc[:, -1].values != 1).astype(int)  # 1 = any arrhythmia class (UCI class 1 = normal)
    X = df.iloc[:, :-1]
    X = X.loc[:, X.nunique() > 1]  # drop constant columns
    names = [f"f{c}" for c in X.columns]
    return X.values.astype(float), y, names, []


def load_dataset(name):
    if name == "german":
        return _german()
    if name == "pima":
        return _pima()
    if name == "gmsc":
        return _gmsc()
    if name == "acs_income":
        return _acs("income")
    if name == "acs_pubcov":
        return _acs("pubcov")
    if name == "arrhythmia":
        return _arrhythmia()
    raise ValueError(name)


def build_model(kind, cat_idx, n_features, seed):
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.neural_network import MLPClassifier
    num_idx = [i for i in range(n_features) if i not in cat_idx]

    def pre():
        tr = []
        if num_idx:
            tr.append(("num", StandardScaler(), num_idx))
        if cat_idx:
            tr.append(("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=0.01,
                                            sparse_output=False), list(cat_idx)))
        return ColumnTransformer(tr)

    if kind == "lr":
        return make_pipeline(pre(), LogisticRegression(C=1.0, max_iter=2000))
    if kind == "mlp":
        return make_pipeline(pre(), MLPClassifier((64, 64), alpha=1e-3, early_stopping=True, max_iter=300,
                                                  random_state=seed))
    if kind == "rf":
        return RandomForestClassifier(n_estimators=50, min_samples_leaf=5, max_depth=14, max_features="sqrt",
                                      n_jobs=1, random_state=seed)
    if kind == "xgb":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.8,
                             colsample_bytree=0.8, n_jobs=1, random_state=seed, tree_method="hist")
    raise ValueError(kind)


class CountingFn:
    """Wraps predict_proba[:,1]; counts rows evaluated."""

    def __init__(self, model):
        self.model = model
        self.rows = 0

    def __call__(self, X):
        X = np.asarray(X, dtype=float)
        self.rows += len(X)
        return self.model.predict_proba(X)[:, 1]
