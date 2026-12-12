"""Datasets, models, explainers, metrics. Shared by all experiment scripts."""
import os, sys, time, json, itertools
import numpy as np, pandas as pd

RAW = "/work/data/raw"
CACHE = "/work/data/cache"
os.makedirs(CACHE, exist_ok=True)

# ----------------------------------------------------------------------------- data
def _german():
    cols = ["status", "duration", "history", "purpose", "amount", "savings", "employment", "rate", "personal",
            "debtors", "residence", "property", "age", "other_plans", "housing", "credits", "job", "liable",
            "telephone", "foreign", "target"]
    df = pd.read_csv(f"{RAW}/german/german.data", sep=" ", header=None, names=cols)
    y = (df.pop("target") == 2).astype(int).values            # 1 = bad credit risk
    nominal = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    X = pd.get_dummies(df, columns=nominal, dtype=float)
    return X.astype(float), y

def _pima():
    df = pd.read_csv(f"{RAW}/pima/pima.csv")
    y = (df.pop("__target__") == "tested_positive").astype(int).values
    return df.astype(float), y

def _gmsc(n_max=40000, seed=0):
    df = pd.read_csv(f"{RAW}/gmsc/gmsc.csv")
    y = (df.pop("__target__") == "Yes").astype(int).values   # serious delinquency within 2 years
    X = df.astype(float)
    X = X.fillna(X.median())                                   # MonthlyIncome, NumberOfDependents
    return _subsample(X, y, n_max, seed)

def _subsample(X, y, n_max, seed):
    if len(X) <= n_max:
        return X, y
    idx = np.random.RandomState(seed).choice(len(X), n_max, replace=False)
    return X.iloc[idx].reset_index(drop=True), y[idx]

def _acs(task, n_max=40000, seed=0):
    from folktables import ACSDataSource, ACSIncome, ACSEmployment
    src = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=f"{RAW}/acs")
    d = src.get_data(states=["CA"], download=False)
    T = {"income": ACSIncome, "employment": ACSEmployment}[task]
    X, y, _ = T.df_to_pandas(d)
    X = X.astype(float).reset_index(drop=True); y = y.values.ravel().astype(int)
    return _subsample(X, y, n_max, seed)

def _arrhythmia():
    df = pd.read_csv(f"{RAW}/arrhythmia/arrhythmia.data", header=None, na_values="?")
    y = (df.iloc[:, -1] != 1).astype(int).values              # 1 = any arrhythmia class, 0 = normal
    X = df.iloc[:, :-1].astype(float)
    X = X.fillna(X.median())
    X = X.loc[:, X.std() > 0]
    X.columns = [f"f{c}" for c in X.columns]
    return X, y

LOADERS = {"pima": _pima, "gmsc": _gmsc, "acs_income": lambda: _acs("income"),
           "acs_employment": lambda: _acs("employment"), "german": _german, "arrhythmia": _arrhythmia}

def load_dataset(name):
    X, y = LOADERS[name]()
    return X.reset_index(drop=True), np.asarray(y)

# ----------------------------------------------------------------------------- models
def make_model(kind, seed):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.neural_network import MLPClassifier
    import xgboost as xgb
    if kind == "lr":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
    if kind == "rf":
        return RandomForestClassifier(n_estimators=100, min_samples_leaf=5, n_jobs=1, random_state=seed)
    if kind == "xgb":
        return xgb.XGBClassifier(n_estimators=150, max_depth=4, learning_rate=0.1, subsample=0.8,
                                 colsample_bytree=0.8, n_jobs=1, random_state=seed, tree_method="hist")
    if kind == "mlp":
        return make_pipeline(StandardScaler(), MLPClassifier((64, 64), alpha=1e-3, early_stopping=True,
                                                              max_iter=300, random_state=seed))
    raise ValueError(kind)

class CountingF:
    """Callable p(y=1|x); counts model-evaluated rows (the unit of compute budget)."""
    def __init__(self, model):
        self.model = model; self.rows = 0
    def __call__(self, X):
        X = np.asarray(X, dtype=float)
        self.rows += len(X)
        return self.model.predict_proba(X)[:, 1]

def prepare(dataset, model_kind, seed=0, n_bg=50, n_inst=100):
    """Train model, draw background and instances. Returns dict."""
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score
    X, y = load_dataset(dataset)
    Xtr, Xte, ytr, yte = train_test_split(X.values, y, test_size=0.3, stratify=y, random_state=seed)
    m = make_model(model_kind, seed).fit(Xtr, ytr)
    auc = roc_auc_score(yte, m.predict_proba(Xte)[:, 1])
    rs = np.random.RandomState(1000 + seed)
    bg = Xtr[rs.choice(len(Xtr), n_bg, replace=False)]
    inst = Xte[rs.choice(len(Xte), min(n_inst, len(Xte)), replace=False)]
    return dict(model=m, bg=bg, X=inst, auc=auc, names=list(X.columns), d=X.shape[1], ntr=len(Xtr), pos_rate=float(y.mean()))

# ----------------------------------------------------------------------------- explainers
import shap
from math import comb

def n_default(d):
    """shap.KernelExplainer's 'auto' budget (coalition evaluations): 2d + 2**11."""
    return 2 * d + 2 ** 11

def run_kernel(f, bg, x, nsamples, seed, l1_reg):
    """One KernelExplainer run. l1_reg: 'num_features(10)' (library default since shap 0.47) or False."""
    np.random.seed(seed)
    ke = shap.KernelExplainer(f, bg)
    return np.asarray(ke.shap_values(x[None, :], nsamples=int(nsamples), l1_reg=l1_reg, silent=True)).reshape(-1)

def run_perm(f, bg, x, max_evals, seed):
    """One PermutationExplainer run (antithetic forward/reverse permutations)."""
    masker = shap.maskers.Independent(bg, max_samples=len(bg))
    pe = shap.explainers.Permutation(f, masker, seed=int(seed))
    ex = pe(x[None, :], max_evals=int(max_evals), silent=True)
    return np.asarray(ex.values).reshape(-1)

def exact_enum(f, bg, x, chunk_rows=2_000_000):
    """Exact interventional Shapley values by enumerating all 2^d coalitions (d <= ~16).
    v(S) = mean_b f(x_S, bg_b,~S)."""
    d = len(x); nb = len(bg)
    masks = ((np.arange(2 ** d)[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)   # (2^d, d)
    v = np.empty(2 ** d)
    per = max(1, chunk_rows // nb)
    for s in range(0, 2 ** d, per):
        m = masks[s:s + per]
        Z = np.where(m[:, None, :], x[None, None, :], bg[None, :, :]).reshape(-1, d)
        v[s:s + per] = f(Z).reshape(len(m), nb).mean(1)
    sizes = masks.sum(1)
    w = np.array([1.0 / (d * comb(d - 1, k)) for k in range(d)])          # weight of S (|S|=k) for adding j
    phi = np.zeros(d)
    idx = np.arange(2 ** d)
    for j in range(d):
        without = idx[~masks[:, j]]
        phi[j] = np.sum(w[sizes[without]] * (v[without | (1 << j)] - v[without]))
    return phi

def tree_exact(model, bg, X):
    """Interventional TreeSHAP in probability space (exact, deterministic given bg)."""
    ex = shap.TreeExplainer(model, data=bg, feature_perturbation="interventional", model_output="probability")
    return np.asarray(ex.shap_values(X, check_additivity=False))

# ----------------------------------------------------------------------------- metrics
def topk(phi, k):
    return np.argsort(-np.abs(phi), kind="stable")[:k]

def rbo_ext(a, b, p=0.9):
    """Extrapolated rank-biased overlap (Webber et al. 2010, eq. 32) for two equal-length rankings without ties."""
    k = len(a); sa, sb = set(), set(); s = 0.0; X_k = 0
    for i in range(1, k + 1):
        sa.add(a[i - 1]); sb.add(b[i - 1])
        X_i = len(sa & sb)
        s += (X_i / i) * p ** i
        X_k = X_i
    return (X_k / k) * p ** k + ((1 - p) / p) * s

def pair_metrics(u, v, ks=(1, 3, 5), rbo_depth=10):
    """Agreement between two attribution vectors u, v (ranking by |phi|). Returns dict."""
    out = {}
    for k in ks:
        a, b = topk(u, k), topk(v, k)
        out[f"ov{k}"] = len(set(a) & set(b)) / k
        out[f"eq{k}"] = float(set(a) == set(b))
    dep = min(rbo_depth, len(u))
    out["rbo"] = rbo_ext(list(topk(u, dep)), list(topk(v, dep)))
    return out

def ref_metrics(phi, ref, ks=(1, 3, 5), rbo_depth=10):
    out = pair_metrics(phi, ref, ks, rbo_depth)
    out["rel_l2"] = float(np.linalg.norm(phi - ref) / (np.linalg.norm(ref) + 1e-12))
    t3 = topk(ref, 3)
    out["sign3"] = float(np.mean(np.sign(phi[t3]) == np.sign(ref[t3])))   # sign agreement on reference top-3
    return out
