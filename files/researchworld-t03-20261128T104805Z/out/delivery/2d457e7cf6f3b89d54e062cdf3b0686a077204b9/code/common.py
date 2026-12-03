"""Data, models, background and instances shared by every experiment.

The primary explained output of every model is the log-odds of P(y=1 | x) (logit_fn); the probability
output (prob_fn) is the secondary arm where enumeration is feasible. Explained features are the raw columns
of the table (categorical attributes as integer codes); models one-hot them internally where they need it.
"""
import os
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DATA_DIR = os.environ.get("SHAP_DATA_DIR", "/hutian/data")

N_INSTANCES = 100
N_BACKGROUND = 50  # Brief s3: m = 50 background rows, same for estimator and target
SPLIT_SEED = 0

GERMAN_COLUMNS = [
    "status", "duration", "history", "purpose", "amount", "savings", "employment",
    "installment_rate", "personal_status", "other_debtors", "residence", "property",
    "age", "other_installment", "housing", "existing_credits", "job", "liable",
    "telephone", "foreign",
]
GERMAN_NUMERIC = ["duration", "amount", "installment_rate", "residence", "age", "existing_credits", "liable"]
ACS_FEATURES = ["AGEP", "COW", "SCHL", "MAR", "OCCP", "POBP", "RELP", "WKHP", "SEX", "RAC1P"]
ACS_NUMERIC = ["AGEP", "WKHP"]
ACS_EMP_FEATURES = ["AGEP", "SCHL", "MAR", "RELP", "DIS", "ESP", "CIT", "MIG", "MIL", "ANC", "NATIVITY",
                    "DEAR", "DEYE", "DREM", "SEX", "RAC1P"]  # folktables ACSEmployment, d = 16
ACS_EMP_NUMERIC = ["AGEP"]
ARR_D_MAX = 279
ARR_PERM = np.random.default_rng(0).permutation(ARR_D_MAX)  # nested feature subsets for the d-curve


def load_german():
    """UCI Statlog German Credit: 1000 rows, 20 attributes. Positive class = bad risk (UCI label 2)."""
    df = pd.read_csv(os.path.join(DATA_DIR, "german.data"), sep=r"\s+", header=None)
    X = df.iloc[:, :20].copy()
    X.columns = GERMAN_COLUMNS
    for c in GERMAN_COLUMNS:
        if c not in GERMAN_NUMERIC:
            X[c] = X[c].astype("category").cat.codes
    y = (df.iloc[:, 20].values == 2).astype(int)
    return X, y


PLANTED_ADD = ["duration", "amount", "age", "installment_rate", "existing_credits"]  # weak additive part
PLANTED_PAR = ["status", "savings", "property"]  # three-way product: the planted interaction


def planted_label(X):
    """Semi-synthetic stress bed: German features, a planted label with a three-way interaction.

    Each attribute is split at its median (s = +1 / -1). logit = 0.5 * sum of s over PLANTED_ADD + 4.0 * product of s
    over PLANTED_PAR; y ~ Bernoulli(sigmoid(logit)) with a fixed seed. The product has no first-order effect, so a
    model that learns it carries interaction content. Labelled synthetic: it supports the boundary statement only.
    """
    s = {c: np.where(X[c].values > np.median(X[c].values), 1.0, -1.0) for c in PLANTED_ADD + PLANTED_PAR}
    logit = 0.5 * sum(s[c] for c in PLANTED_ADD) + 4.0 * np.prod([s[c] for c in PLANTED_PAR], axis=0)
    return (np.random.default_rng(SPLIT_SEED + 7).random(len(X)) < 1 / (1 + np.exp(-logit))).astype(int)


def load_acs(task_name="ACSIncome", features=ACS_FEATURES):
    """folktables task on the 2018 1-year California person file.

    Train: 50,000 random rows. Instance pool: 20,000 other random rows (disjoint).
    """
    import folktables
    from folktables import ACSDataSource

    src = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person",
                        root_dir=os.path.join(DATA_DIR, "folktables"))
    acs = src.get_data(states=["CA"], download=False)
    X, y, _ = getattr(folktables, task_name).df_to_numpy(acs)
    X = pd.DataFrame(X, columns=features)
    idx = np.random.default_rng(SPLIT_SEED).permutation(len(X))
    tr, pool = idx[:50_000], idx[50_000:70_000]
    return X.iloc[tr].reset_index(drop=True), y[tr], X.iloc[pool].reset_index(drop=True), y[pool]


def load_arrhythmia(d):
    """UCI Arrhythmia: 452 rows, 279 attributes; positive = any arrhythmia class (label != 1, normal).

    Missing values ('?') are imputed with the training median. The d attributes are the first d of a fixed
    permutation (ARR_PERM), so the subsets are nested across d; the model is refit on each subset.
    """
    df = pd.read_csv(os.path.join(DATA_DIR, "arrhythmia", "arrhythmia.data"), header=None, na_values="?")
    X = df.iloc[:, :ARR_D_MAX].copy()
    X.columns = [f"a{i}" for i in range(ARR_D_MAX)]
    y = (df.iloc[:, ARR_D_MAX].values != 1).astype(int)
    cols = [f"a{i}" for i in ARR_PERM[:d]]
    Xtr, Xte, ytr, yte = train_test_split(X[cols], y, test_size=0.2, stratify=y, random_state=SPLIT_SEED)
    med = Xtr.median()
    return Xtr.fillna(med).reset_index(drop=True), ytr, Xte.fillna(med).reset_index(drop=True), yte


def load_dataset(name, d=None):
    """Return (X_train, y_train, X_test, y_test, features, numeric) with the instances drawn from X_test.

    `d` selects the first d attributes of the Arrhythmia permutation (only for name "arrhythmia").
    """
    if name == "german":
        X, y = load_german()
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SPLIT_SEED)
        return (Xtr.reset_index(drop=True), ytr, Xte.reset_index(drop=True), yte,
                GERMAN_COLUMNS, GERMAN_NUMERIC)
    if name == "german_planted":
        X, _ = load_german()
        y = planted_label(X)
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SPLIT_SEED)
        return (Xtr.reset_index(drop=True), ytr, Xte.reset_index(drop=True), yte,
                GERMAN_COLUMNS, GERMAN_NUMERIC)
    if name == "acs":
        Xtr, ytr, Xte, yte = load_acs()
        return Xtr, ytr, Xte, yte, ACS_FEATURES, ACS_NUMERIC
    if name == "acs_employment":
        Xtr, ytr, Xte, yte = load_acs("ACSEmployment", ACS_EMP_FEATURES)
        return Xtr, ytr, Xte, yte, ACS_EMP_FEATURES, ACS_EMP_NUMERIC
    if name == "arrhythmia":
        Xtr, ytr, Xte, yte = load_arrhythmia(d)
        return Xtr, ytr, Xte, yte, list(Xtr.columns), list(Xtr.columns)
    raise ValueError(name)


def make_model(model_name, features, numeric, seed, depth=3):
    """Pipeline on the raw explained features. LR and MLP one-hot the categorical codes; depth is the GBDT max depth."""
    cat = [f for f in features if f not in numeric]
    if model_name in ("LR", "MLP"):
        pre = ColumnTransformer(
            [("num", StandardScaler(), numeric),
             ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20), cat)],
        )
        if model_name == "LR":
            clf = LogisticRegression(max_iter=2000)
        else:
            clf = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, early_stopping=True,
                                random_state=seed)
        return make_pipeline(pre, clf)
    if model_name == "GBDT":
        return GradientBoostingClassifier(n_estimators=100, max_depth=depth, subsample=0.8, random_state=seed)
    if model_name == "RF":
        return RandomForestClassifier(n_estimators=100, min_samples_leaf=5, n_jobs=1, random_state=seed)
    raise ValueError(model_name)


def fit_model(dataset, model_name, seed, d=None, depth=3):
    """Train one model on the dataset's training split with the given model seed."""
    Xtr, ytr, _, _, features, numeric = load_dataset(dataset, d)
    model = make_model(model_name, features, numeric, seed, depth)
    model.fit(Xtr, ytr)
    return model


CHUNK = 100_000  # rows per model call: bounds the memory of the one-hot and DataFrame copies


def prob_fn(model, features):
    """Secondary explained output f(X) = P(y=1 | x) for a 2-d float array with the raw feature columns."""
    def one(X):
        frame = pd.DataFrame(np.asarray(X, dtype=float), columns=features)
        return model.predict_proba(frame)[:, 1]

    def f(X):
        X = np.asarray(X, dtype=float)
        return np.concatenate([one(X[i:i + CHUNK]) for i in range(0, len(X), CHUNK)]) if len(X) else np.empty(0)
    return f


def logit_fn(model, features):
    """Primary explained output f(X) = log-odds of P(y=1 | x). Uses the model's raw score where it has one
    (LR, GBDT: exact, no round trip through the probability); MLP takes log(p / (1 - p))."""
    def one(X):
        frame = pd.DataFrame(np.asarray(X, dtype=float), columns=features)
        if hasattr(model, "decision_function"):
            return np.asarray(model.decision_function(frame), dtype=float)
        p = np.clip(model.predict_proba(frame)[:, 1], 1e-300, 1 - 1e-16)
        return np.log(p) - np.log1p(-p)

    def f(X):
        X = np.asarray(X, dtype=float)
        return np.concatenate([one(X[i:i + CHUNK]) for i in range(0, len(X), CHUNK)]) if len(X) else np.empty(0)
    return f


def background_and_instances(dataset, d=None, m=N_BACKGROUND):
    """Background (N_BACKGROUND train rows) and instances (N_INSTANCES test rows); fixed for all seeds.
    m != N_BACKGROUND (the background-size sweep) draws its own m rows with a seed of its own; the instances do not change."""
    Xtr, _, Xte, _, features, numeric = load_dataset(dataset, d)
    rng = np.random.default_rng(SPLIT_SEED + 1)
    bg = Xtr.iloc[rng.choice(len(Xtr), N_BACKGROUND, replace=False)].values.astype(float)
    inst_idx = rng.choice(len(Xte), min(N_INSTANCES, len(Xte)), replace=False)  # Arrhythmia's test split has 91 rows
    inst = Xte.iloc[inst_idx].values.astype(float)
    if m != N_BACKGROUND:
        rng_m = np.random.default_rng(SPLIT_SEED + 100 + m)
        bg = Xtr.iloc[rng_m.choice(len(Xtr), m, replace=False)].values.astype(float)
    return bg, inst, inst_idx, features, numeric
