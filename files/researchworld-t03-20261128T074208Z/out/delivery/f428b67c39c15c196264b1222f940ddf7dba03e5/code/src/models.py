import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.neural_network import MLPClassifier

def _prep(cat):
    cols = np.where(cat)[0]; num = np.where(~cat)[0]
    return ColumnTransformer([("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cols),
                              ("sc", StandardScaler(), num)])

def make_model(kind, seed, cat):
    if kind == "lr":
        return make_pipeline(_prep(cat), LogisticRegression(C=1.0, max_iter=2000))
    if kind == "mlp":
        return make_pipeline(_prep(cat), MLPClassifier((64, 64), alpha=1.0, max_iter=300, random_state=seed))
    if kind == "rf":
        return RandomForestClassifier(100, min_samples_leaf=5, max_features="sqrt", n_jobs=1, random_state=seed)
    if kind == "gbdt":
        return GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, subsample=0.8, random_state=seed)
    raise ValueError(kind)

def fast(model, cat):
    """Fast forward pass for the pipeline models (LR always; MLP unless many categorical columns, where sklearn is quicker)."""
    if not hasattr(model, "named_steps"): return model
    return FastPipe(model, cat)


def _forward(clf, Zt):
    if hasattr(clf, "coefs_"):
        h = Zt
        for l, (W, b) in enumerate(zip(clf.coefs_, clf.intercepts_)):
            h = h @ W + b
            if l < len(clf.coefs_) - 1: h = np.maximum(h, 0)
        return h[:, 0]
    return (Zt @ clf.coef_.T + clf.intercept_)[:, 0]

def predict_fn(model, output="prob"):
    """f(X) -> explained scalar: P(y=1) ("prob", primary) or the raw score ("logit", secondary/control cells)."""
    if output == "prob":
        return lambda X: model.predict_proba(np.asarray(X, dtype=float))[:, 1]
    if isinstance(model, FastPipe):
        return lambda X: model.decision_function(np.asarray(X, dtype=float))
    if hasattr(model, "named_steps"):
        return lambda X: _forward(model[-1], model[0].transform(np.asarray(X, dtype=float)))
    return lambda X: model.decision_function(np.asarray(X, dtype=float))


class FastPipe:
    """Numerically identical (to float tolerance) fast forward pass of a fitted sklearn Pipeline(prep, LR|MLP):
    builds the one-hot/standardised design matrix with array indexing instead of sklearn's per-call transformer overhead."""
    def __init__(self, pipe, cat):
        prep, clf = pipe[0], pipe[-1]
        self.d = len(cat); oh = prep.named_transformers_["oh"]; sc = prep.named_transformers_["sc"]
        self.cols = np.where(cat)[0]; self.num = np.where(~cat)[0]
        self.cats = [np.asarray(c, float) for c in getattr(oh, "categories_", [])]
        self.offs = np.cumsum([0] + [len(c) for c in self.cats])
        self.mean, self.scale = sc.mean_, sc.scale_
        self.clf = clf
        if hasattr(clf, "coefs_"):
            self.Ws = [w.astype(np.float64) for w in clf.coefs_]; self.bs = [b.astype(np.float64) for b in clf.intercepts_]
        else:
            self.Ws = [clf.coef_.T.astype(np.float64)]; self.bs = [clf.intercept_.astype(np.float64)]
        self.mlp = hasattr(clf, "coefs_")
        self.p_oh = self.offs[-1]
    # kept for the closed-form LR attribution: per-column additive tables of the logit
    @property
    def tables(self):
        W = self.Ws[0]; t = {}
        for q, j in enumerate(self.cols):
            t[j] = ("cat", self.cats[q], W[self.offs[q]:self.offs[q + 1]])
        for q, j in enumerate(self.num):
            t[j] = ("num", self.mean[q], self.scale[q], W[self.p_oh + q])
        return t
    @property
    def b(self): return self.bs[0]
    def decision_function(self, X):
        n = len(X); Z = np.zeros((n, self.p_oh + len(self.num)))
        r = np.arange(n)
        for q, j in enumerate(self.cols):
            c = self.cats[q]; idx = np.clip(np.searchsorted(c, X[:, j]), 0, len(c) - 1)
            ok = c[idx] == X[:, j]                       # unknown category -> all-zero one-hot (handle_unknown=ignore)
            Z[r[ok], self.offs[q] + idx[ok]] = 1.0
        Z[:, self.p_oh:] = (X[:, self.num] - self.mean) / self.scale
        h = Z
        for l, (W, b) in enumerate(zip(self.Ws, self.bs)):
            h = h @ W + b
            if self.mlp and l < len(self.Ws) - 1: h = np.maximum(h, 0)
        return h[:, 0]
    def predict_proba(self, X):
        p = 1.0 / (1.0 + np.exp(-self.decision_function(X)))
        return np.stack([1 - p, p], 1)
