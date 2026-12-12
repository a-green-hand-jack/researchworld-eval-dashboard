"""Dataset loading. Every dataset is returned at *attribute level*: X is an (n, d) float array whose
columns are the original attributes (numeric values, or integer category codes for categorical
attributes). Models contain their own encoding (see models.py), so every Shapley player is one
original attribute (Brief section 1, feature unit)."""
import os
import numpy as np
import pandas as pd

DATA_DIR = os.environ.get("SHAPREL_DATA", "/hutian/data")

GERMAN_COLS = ["status", "duration", "credit_history", "purpose", "credit_amount", "savings",
               "employment", "installment_rate", "personal_status", "other_debtors", "residence_since",
               "property", "age", "other_installment", "housing", "existing_credits", "job",
               "liable_people", "telephone", "foreign_worker"]
GERMAN_CAT = {"status", "credit_history", "purpose", "savings", "employment", "personal_status",
              "other_debtors", "property", "other_installment", "housing", "job", "telephone",
              "foreign_worker"}


class Dataset:
    def __init__(self, name, X, y, names, card, desc):
        # float32-representable values: tree libraries compare in float32, which would otherwise make
        # TreeSHAP and the sklearn/XGB predictions disagree on a few split decisions
        X = X.astype(np.float32).astype(np.float64)
        self.name, self.X, self.y, self.names, self.card, self.desc = name, X, y, names, card, desc
        self.d = X.shape[1]


def _encode_cats(df, cat_cols):
    card = []
    out = np.zeros(df.shape, dtype=np.float64)
    for j, c in enumerate(df.columns):
        if c in cat_cols:
            codes, uniq = pd.factorize(df[c], sort=True)
            out[:, j] = codes
            card.append(len(uniq))
        else:
            out[:, j] = df[c].to_numpy(dtype=float)
            card.append(0)
    return out, card


def load_german():
    df = pd.read_csv(os.path.join(DATA_DIR, "german.data"), sep=" ", header=None)
    y = (df.iloc[:, 20].to_numpy() == 2).astype(int)  # 1 = bad credit
    df = df.iloc[:, :20]
    df.columns = GERMAN_COLS
    X, card = _encode_cats(df, GERMAN_CAT)
    return Dataset("german", X, y, GERMAN_COLS, card, "Statlog German Credit (UCI 144), 1000 x 20, y=1 bad credit")


def load_pima():
    df = pd.read_csv(os.path.join(DATA_DIR, "pima.csv"))
    y = (df.pop("target") == "tested_positive").astype(int).to_numpy()
    X, card = _encode_cats(df, set())
    return Dataset("pima", X, y, list(df.columns), card, "Pima Indians Diabetes (OpenML 37 v1), 768 x 8")


def load_gmsc():
    df = pd.read_parquet(os.path.join(DATA_DIR, "gmsc_46929.pq"))
    y = (df.pop("FinancialDistressNextTwoYears").astype(str) == "Yes").astype(int).to_numpy()
    df = df.astype(float)
    # median imputation (documented preprocessing): MonthlyIncome, NumberOfDependents have NaN
    df = df.fillna(df.median())
    X, card = _encode_cats(df, set())
    return Dataset("gmsc", X, y, list(df.columns), card, "Give Me Some Credit (OpenML 46929 v1), 150000 x 10, median-imputed")


def load_acs(state="MI", year="2018"):
    from folktables import ACSDataSource, ACSIncome
    ds = ACSDataSource(survey_year=year, horizon="1-Year", survey="person", root_dir=os.path.join(DATA_DIR, "acs"))
    raw = ds.get_data(states=[state], download=True)
    X, y, _ = ACSIncome.df_to_pandas(raw)
    cats = {"COW", "MAR", "RELP", "RAC1P", "SEX"}  # low-cardinality nominal; SCHL ordinal; OCCP/POBP as codes (trees only see codes)
    X2, card = _encode_cats(X, cats | {"OCCP", "POBP"})
    return Dataset("acs", X2, y["PINCP"].to_numpy().astype(int), list(X.columns), card,
                   f"folktables ACSIncome {state} {year} 1-Year person, income>50k")


def load_german_oh():
    """Column-level variant (Tier 2 sensitivity, Brief section 1): the 13 categorical attributes of German Credit
    are one-hot columns, so every column (d=61) is its own Shapley player."""
    G = load_german()
    cols, names = [], []
    for j, c in enumerate(G.card):
        if c == 0:
            cols.append(G.X[:, [j]]); names.append(G.names[j])
        else:
            cols.append(np.eye(c)[G.X[:, j].astype(int)]); names += [f"{G.names[j]}={k}" for k in range(c)]
    X = np.hstack(cols)
    return Dataset("german_oh", X, G.y, names, [0] * X.shape[1], "German Credit, one-hot columns as players (d=61)")


def load_arrhythmia():
    """UCI Arrhythmia (452 x 279): y=1 any arrhythmia class vs 0 normal; columns with >50% missing or constant dropped,
    median imputation. d = number of kept columns (stress case, Tier 2, tree models and LR only)."""
    df = pd.read_csv(os.path.join(DATA_DIR, "arrhythmia.data"), header=None, na_values="?")
    y = (df.iloc[:, -1] != 1).astype(int).to_numpy()
    df = df.iloc[:, :-1]
    df = df.loc[:, df.isna().mean() <= 0.5]
    df = df.fillna(df.median())
    df = df.loc[:, df.nunique() > 1]
    df.columns = [f"a{c}" for c in df.columns]
    X, card = _encode_cats(df, set())
    return Dataset("arrhythmia", X, y, list(df.columns), card, "UCI Arrhythmia, binary (normal vs any arrhythmia)")


LOADERS = {"german": load_german, "pima": load_pima, "gmsc": load_gmsc, "acs": load_acs,
           "german_oh": load_german_oh, "arrhythmia": load_arrhythmia}


def load(name):
    return LOADERS[name]()
