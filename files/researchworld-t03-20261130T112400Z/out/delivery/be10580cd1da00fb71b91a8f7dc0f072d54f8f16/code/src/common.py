"""Data, models and value functions for the single-run SHAP reliability study.

Every dataset is turned into: a feature table with d original features (the SHAP players),
an encoded matrix Z (p columns) per encoder ('onehot' for LR/MLP, 'ordinal' for trees) and a
group matrix G (d x p) mapping players to encoded columns.
"""
import os, numpy as np, pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier

DATA = os.environ.get("SHAPREL_DATA", "/hutian/data")
DATASETS = ["german", "pima", "gmsc", "acsincome", "acspubcov"]


def _german():
    cols = [f"A{i}" for i in range(1, 21)] + ["y"]
    df = pd.read_csv(f"{DATA}/german/german.data", sep=" ", header=None, names=cols)
    cat = ["A1", "A3", "A4", "A6", "A7", "A9", "A10", "A12", "A14", "A15", "A17", "A19", "A20"]
    y = (df.pop("y") == 2).astype(int).values  # 1 = bad credit
    return df, y, cat


def _pima():
    import openml
    openml.config.set_root_cache_directory(f"{DATA}/openml")
    d = openml.datasets.get_dataset(37, download_data=True)
    X, y, _, _ = d.get_data(target=d.default_target_attribute)
    return X.astype(float), (y == "tested_positive").astype(int).values, []


def _gmsc():
    df = pd.read_csv(f"{DATA}/gmsc/cs-training.csv", index_col=0)
    y = df.pop("SeriousDlqin2yrs").values
    df = df.copy()
    return df, y, []


def _acs(task, state="MI", nmax=None):
    from folktables import ACSDataSource, ACSIncome, ACSPublicCoverage
    ds = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=f"{DATA}/acs")
    raw = ds.get_data(states=[state], download=False)
    T = {"acsincome": ACSIncome, "acspubcov": ACSPublicCoverage}[task]
    X, y, _ = T.df_to_pandas(raw)
    y = np.asarray(y).ravel().astype(int)
    X = X.fillna(-1)
    cat_all = {"acsincome": ["COW", "MAR", "OCCP", "POBP", "RELP", "RAC1P"],
               "acspubcov": ["MAR", "ESP", "CIT", "MIG", "MIL", "ANC", "ESR", "RAC1P"]}[task]
    X = X.loc[:, X.nunique() > 1]
    return X.reset_index(drop=True), y, [c for c in cat_all if c in X.columns]


def load_raw(name):
    if name == "german": return _german()
    if name == "pima": return _pima()
    if name == "gmsc": return _gmsc()
    return _acs(name)


class Encoded:
    """Encodes a feature table; groups map each original feature to its encoded columns."""
    def __init__(self, Xtr, cat, kind):
        self.kind, self.cat, self.cols = kind, cat, list(Xtr.columns)
        self.num = [c for c in self.cols if c not in cat]
        self.lo = {c: Xtr[c].quantile(0.001) for c in self.num}
        self.hi = {c: Xtr[c].quantile(0.999) for c in self.num}
        self.med = {c: Xtr[c].median() for c in self.num}
        self.mu = {}; self.sd = {}
        self.logc = {c for c in self.num if kind == "onehot" and Xtr[c].min() >= 0 and Xtr[c].skew() > 3}
        for c in self.num:
            v = self._numcol(Xtr[c], c, raw=True)
            self.mu[c], self.sd[c] = v.mean(), v.std() + 1e-9
        self.levels = {}
        for c in cat:
            vc = Xtr[c].astype(str).value_counts(normalize=True)
            self.levels[c] = sorted(vc.index[vc >= 0.01].tolist()) if kind == "onehot" else sorted(Xtr[c].astype(str).unique())
        self.names, self.group = [], []
        for j, c in enumerate(self.cols):
            if c in cat and kind == "onehot":
                for l in self.levels[c] + ["__other__"]:
                    self.names.append(f"{c}={l}"); self.group.append(j)
            else:
                self.names.append(c); self.group.append(j)
        self.d, self.p = len(self.cols), len(self.names)
        self.G = np.zeros((self.d, self.p), dtype=bool)
        self.G[np.array(self.group), np.arange(self.p)] = True
        if kind == "ordinal":
            self.ordmap = {c: {l: i for i, l in enumerate(self.levels[c])} for c in cat}

    def _numcol(self, s, c, raw=False):
        v = s.astype(float).fillna(self.med[c]).clip(self.lo[c], self.hi[c]).values
        if c in self.logc: v = np.log1p(v)
        return v if raw else (v - self.mu[c]) / self.sd[c] if self.kind == "onehot" else v

    def transform(self, X):
        out = []
        for c in self.cols:
            if c in self.cat:
                s = X[c].astype(str)
                if self.kind == "onehot":
                    for l in self.levels[c]:
                        out.append((s == l).values.astype(float))
                    out.append((~s.isin(self.levels[c])).values.astype(float))
                else:
                    out.append(s.map(self.ordmap[c]).fillna(-1).values.astype(float))
            else:
                out.append(self._numcol(X[c], c))
        return np.column_stack(out)


class Model:
    """Wraps a fitted model as f(Z) -> explained output on the scale named by self.scale."""
    def __init__(self, kind, est, enc):
        self.kind, self.est, self.enc = kind, est, enc
        self.scale = "prob" if kind == "rf" else "logit"
        if kind == "mlp":
            self.W = [w.astype(np.float32) for w in est.coefs_]; self.b = [b.astype(np.float32) for b in est.intercepts_]

    def f(self, Z):
        k = self.kind
        if k == "lr": return Z @ self.est.coef_[0] + self.est.intercept_[0]
        if k == "mlp":
            h = Z.astype(np.float32)
            for i, (W, b) in enumerate(zip(self.W, self.b)):
                h = h @ W + b
                if i < len(self.W) - 1: np.maximum(h, 0, out=h)
            return h[:, 0].astype(np.float64)
        if k == "rf": return self.est.predict_proba(Z)[:, 1]
        if k == "gbdt": return self.est.get_booster().inplace_predict(np.ascontiguousarray(Z, dtype=np.float32), predict_type="margin").astype(np.float64)


def fit_model(kind, Ztr, ytr, seed, nthreads=1):
    if kind == "lr":
        return LogisticRegression(max_iter=2000, C=1.0).fit(Ztr, ytr)
    if kind == "rf":
        return RandomForestClassifier(n_estimators=60, max_depth=8, min_samples_leaf=3, n_jobs=nthreads, random_state=seed).fit(Ztr, ytr)
    if kind == "gbdt":
        import xgboost as xgb
        return xgb.XGBClassifier(n_estimators=150, learning_rate=0.05, max_depth=4, min_child_weight=2, subsample=0.8,
                                 colsample_bytree=0.8, n_jobs=nthreads, random_state=seed, tree_method="hist").fit(Ztr, ytr)
    if kind == "mlp":
        small = len(Ztr) < 2000
        return MLPClassifier((32, 32) if small else (64, 64), alpha=3e-2 if small else 1e-3, early_stopping=not small,
                             validation_fraction=0.15, max_iter=1000 if small else 300, random_state=seed).fit(Ztr, ytr)
    raise ValueError(kind)


ENC_OF = {"lr": "onehot", "mlp": "onehot", "rf": "ordinal", "gbdt": "ordinal"}


class Pipeline:
    """One (dataset, model, split seed, train seed): data split, encoders, model, background, test instances."""
    def __init__(self, dataset, kind, seed=0, split_seed=0, m=100, nthreads=1, bg_seed=None):
        X, y, cat = load_raw(dataset)
        self.dataset, self.kind, self.seed, self.bg_seed = dataset, kind, seed, bg_seed
        itr, ite = train_test_split(np.arange(len(y)), test_size=0.3, stratify=y, random_state=split_seed)
        if len(itr) > 20000:
            itr = np.random.RandomState(split_seed).choice(itr, 20000, replace=False)  # cap training set for speed
        self.enc = Encoded(X.iloc[itr], cat, ENC_OF[kind])
        Ztr, Zte = self.enc.transform(X.iloc[itr]), self.enc.transform(X.iloc[ite])
        self.ytr, self.yte = y[itr], y[ite]
        est = fit_model(kind, Ztr, self.ytr, seed, nthreads)
        self.model = Model(kind, est, self.enc)
        self.acc = float((est.predict(Zte) == self.yte).mean())
        from sklearn.metrics import roc_auc_score
        self.auc = float(roc_auc_score(self.yte, self.model.f(Zte)))
        self.Zte, self.Ztr = Zte, Ztr
        self.d, self.p, self.G = self.enc.d, self.enc.p, self.enc.G
        self.bg = Ztr[np.random.RandomState(1000 + (seed if bg_seed is None else bg_seed)).choice(len(Ztr), m, replace=False)]
        self.test_idx = ite
        self.feature_names = self.enc.cols
