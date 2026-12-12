"""Tabular models acting on raw integer-coded attribute matrices; score = P(y=1).

LR and MLP encode inside the model (one-hot categoricals, standardised numerics); the encoding is
implemented as per-feature first-layer lookups so that the enormous number of coalition rows needed for
the exact value tables can be evaluated cheaply. Equivalence with sklearn is checked in tests/test_models.py.
"""
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score

MODEL_KINDS = ["lr", "rf", "gb", "mlp"]


def _design(X, cat, levels, mu, sd):
    cols = []
    for j in range(X.shape[1]):
        if cat[j]:
            oh = np.zeros((len(X), levels[j]))
            oh[np.arange(len(X)), X[:, j].astype(int)] = 1.0
            cols.append(oh)
        else:
            cols.append(((X[:, j] - mu[j]) / sd[j])[:, None])
    return np.hstack(cols)


class LookupNet:
    """LR (no hidden layer) or MLP on one-hot/standardised raw attributes, evaluated by lookups."""

    def __init__(self, kind, ds, seed):
        self.kind, self.cat, self.levels = kind, ds["cat"], ds["levels"]
        Xtr, ytr = ds["Xtr"], ds["ytr"]
        self.mu = np.where(self.cat, 0.0, Xtr.mean(0))
        self.sd = np.where(self.cat, 1.0, Xtr.std(0) + 1e-12)
        D = _design(Xtr, self.cat, self.levels, self.mu, self.sd)
        seen = D.any(axis=0)
        if kind == "lr":
            self.clf = LogisticRegression(C=1.0, max_iter=2000).fit(D, ytr)
            W = [self.clf.coef_.T.copy()]; b = [self.clf.intercept_.copy()]
        else:
            self.clf = MLPClassifier(hidden_layer_sizes=(32, 16), alpha=1e-2, max_iter=500, early_stopping=True,
                                     n_iter_no_change=20, random_state=seed).fit(D, ytr)
            W = [w.copy() for w in self.clf.coefs_]; b = [v.copy() for v in self.clf.intercepts_]
        W[0][~seen] = 0.0  # columns never active in training carry no weight
        self.W, self.b = W, b
        # per-feature slices of the first layer
        self.sl, o = [], 0
        for j in range(len(self.cat)):
            w = self.levels[j] if self.cat[j] else 1
            self.sl.append(slice(o, o + w)); o += w
        self.W0 = W[0]

    def design_predict(self, X):  # reference path through the full design matrix
        D = _design(X, self.cat, self.levels, self.mu, self.sd)
        h = D @ self.W[0] + self.b[0]
        return self._tail(h)

    def _tail(self, h):
        if self.kind == "lr":
            z = h[:, 0]
        else:
            for k in range(1, len(self.W)):
                h = np.maximum(h, 0.0) @ self.W[k] + self.b[k]
            z = h[:, 0]
        return 1.0 / (1.0 + np.exp(-z))

    def predict(self, X):
        n = len(X)
        h = np.broadcast_to(self.b[0], (n, self.W0.shape[1])).copy()
        for j in range(X.shape[1]):
            if self.cat[j]:
                h += self.W0[self.sl[j]][X[:, j].astype(int)]
            else:
                h += ((X[:, j] - self.mu[j]) / self.sd[j])[:, None] * self.W0[self.sl[j]]
        return self._tail(h)


class SkTree:
    def __init__(self, kind, ds, seed):
        self.kind = kind
        if kind == "rf":
            self.clf = RandomForestClassifier(n_estimators=100, min_samples_leaf=5, n_jobs=1, random_state=seed)
        else:
            self.clf = GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.1,
                                                  subsample=1.0, random_state=seed)
        self.clf.fit(ds["Xtr"], ds["ytr"])

    def predict(self, X):
        return self.clf.predict_proba(X)[:, 1]


def fit_model(kind, ds, seed=0):
    m = LookupNet(kind, ds, seed) if kind in ("lr", "mlp") else SkTree(kind, ds, seed)
    p = m.predict(ds["Xte"])
    m.test_auc = float(roc_auc_score(ds["yte"], p)); m.test_acc = float(((p > .5) == ds["yte"]).mean())
    return m
