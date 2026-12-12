"""Models. Each model maps raw attribute-level rows (n, d) -> a 1-d score on its explainer-native scale
(log-odds for LR / XGB margin / MLP logit; probability for RF). The encoding (clip, standardize,
one-hot) is *inside* the model so a Shapley player is an original attribute."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score
import xgboost as xgb

MAX_ONEHOT = 30  # categorical attributes with more levels: top (MAX_ONEHOT-1) train levels + "other"


class Encoder:
    """Raw (n, d) -> dense float matrix. Numeric: clip to train [p1,p99] then standardize.
    Categorical: one-hot (rare levels bucketed)."""

    def __init__(self, Xtr, card):
        self.card = card
        self.d = len(card)
        self.num = {}
        self.tab = {}
        self.slices = []
        pos = 0
        for j, c in enumerate(card):
            if c == 0:
                lo, hi = np.percentile(Xtr[:, j], [1, 99])
                if lo == hi:  # (almost) constant / rare binary column: no clipping
                    lo, hi = Xtr[:, j].min(), Xtr[:, j].max()
                v = np.clip(Xtr[:, j], lo, hi)
                self.num[j] = (lo, hi, v.mean(), v.std() + 1e-6)
                self.slices.append(slice(pos, pos + 1)); pos += 1
            else:
                counts = np.bincount(Xtr[:, j].astype(int), minlength=c)
                if c <= MAX_ONEHOT:
                    k = c
                    mapping = np.arange(c)
                else:
                    keep = np.argsort(-counts)[:MAX_ONEHOT - 1]
                    mapping = np.full(c, MAX_ONEHOT - 1)
                    mapping[keep] = np.arange(MAX_ONEHOT - 1)
                    k = MAX_ONEHOT
                self.tab[j] = np.eye(k)[mapping]
                self.slices.append(slice(pos, pos + k)); pos += k
        self.dim = pos

    def __call__(self, X):
        out = np.empty((X.shape[0], self.dim))
        for j in range(self.d):
            s = self.slices[j]
            if j in self.num:
                lo, hi, mu, sd = self.num[j]
                out[:, s.start] = (np.clip(X[:, j], lo, hi) - mu) / sd
            else:
                out[:, s] = self.tab[j][X[:, j].astype(int)]
        return out


class Model:
    def __init__(self, name, scale):
        self.name, self.scale = name, scale

    def __call__(self, X):  # raw -> score
        raise NotImplementedError


class LRModel(Model):
    def __init__(self, Xtr, ytr, card, seed=0, C=1.0):
        super().__init__("lr", "logit")
        self.enc = Encoder(Xtr, card)
        self.clf = LogisticRegression(C=C, max_iter=2000).fit(self.enc(Xtr), ytr)
        self.w, self.b = self.clf.coef_[0], self.clf.intercept_[0]

    def __call__(self, X):
        return self.enc(X) @ self.w + self.b

    def attr_weights(self):
        """Per-attribute linear map: contribution_j(x) = enc(x)[slice_j] @ w[slice_j]."""
        return self.enc.slices, self.w


class MLPModel(Model):
    def __init__(self, Xtr, ytr, card, seed=0, hidden=(64, 64)):
        super().__init__("mlp", "logit")
        self.enc = Encoder(Xtr, card)
        self.clf = MLPClassifier(hidden_layer_sizes=hidden, alpha=1e-2, early_stopping=True,
                                 validation_fraction=0.15, n_iter_no_change=15, max_iter=300,
                                 random_state=seed).fit(self.enc(Xtr), ytr)

    def __call__(self, X):
        h = self.enc(X)
        for W, b in zip(self.clf.coefs_[:-1], self.clf.intercepts_[:-1]):
            h = np.maximum(h @ W + b, 0.0)
        return (h @ self.clf.coefs_[-1] + self.clf.intercepts_[-1])[:, 0]


class RFModel(Model):
    def __init__(self, Xtr, ytr, card, seed=0, min_leaf=3):
        super().__init__("rf", "prob")
        self.clf = RandomForestClassifier(n_estimators=100, min_samples_leaf=min_leaf, max_features="sqrt",
                                          n_jobs=1, random_state=seed).fit(Xtr, ytr)

    def __call__(self, X):
        return self.clf.predict_proba(X)[:, 1]


class XGBModel(Model):
    def __init__(self, Xtr, ytr, card, seed=0):
        super().__init__("xgb", "logit")
        self.clf = xgb.XGBClassifier(n_estimators=150, max_depth=3, learning_rate=0.1, subsample=0.8,
                                     colsample_bytree=0.8, tree_method="hist", n_jobs=1, random_state=seed,
                                     base_score=0.5).fit(Xtr, ytr)
        self.booster = self.clf.get_booster()

    def __call__(self, X):
        return self.booster.inplace_predict(np.ascontiguousarray(X, dtype=np.float32), predict_type="margin").astype(np.float64)


MODELS = {"lr": LRModel, "rf": RFModel, "xgb": XGBModel, "mlp": MLPModel}


def to_prob(model, s):
    return s if model.scale == "prob" else 1.0 / (1.0 + np.exp(-s))


def auc(model, X, y):
    return roc_auc_score(y, model(X))


class Counted:
    """Wraps a model; counts rows passed to the model (the budget B, Brief section 2)."""

    def __init__(self, f):
        self.f, self.rows, self.calls = f, 0, 0

    def __call__(self, X):
        X = np.asarray(X)
        self.rows += X.shape[0]; self.calls += 1
        return self.f(X)
