import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score, accuracy_score
import xgboost as xgb

MODEL_NAMES = ["lr", "rf", "xgb", "mlp"]


class Encoder:
    """Standardise numeric columns, one-hot encode categorical ones (categories seen >= min_count times in train)."""

    def __init__(self, cat_idx, min_count=20):
        self.cat_idx, self.min_count = list(cat_idx), min_count

    def fit(self, X):
        d = X.shape[1]
        self.num_idx = [j for j in range(d) if j not in self.cat_idx]
        self.mu = X[:, self.num_idx].mean(0)
        self.sd = X[:, self.num_idx].std(0) + 1e-9
        self.levels = []
        for j in self.cat_idx:
            u, c = np.unique(X[:, j], return_counts=True)
            self.levels.append(u[c >= self.min_count])
        return self

    def transform(self, X):
        parts = [(X[:, self.num_idx] - self.mu) / self.sd]
        for j, lv in zip(self.cat_idx, self.levels):
            parts.append((X[:, [j]] == lv[None, :]).astype(float))
        return np.concatenate(parts, axis=1)


class Model:
    def __init__(self, name, cat_idx, seed):
        self.name, self.seed = name, seed
        self.enc = Encoder(cat_idx) if name in ("lr", "mlp") else None
        if name == "lr":
            self.clf = LogisticRegression(C=1.0, max_iter=2000)
        elif name == "rf":
            self.clf = RandomForestClassifier(n_estimators=100, min_samples_leaf=3, max_features="sqrt", n_jobs=1, random_state=seed)
        elif name == "xgb":
            self.clf = xgb.XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.8, colsample_bytree=0.8,
                                         n_jobs=1, random_state=seed, tree_method="hist", verbosity=0)
        elif name == "mlp":
            self.clf = MLPClassifier(hidden_layer_sizes=(64, 64), alpha=1e-3, early_stopping=True, max_iter=300, random_state=seed)
        else:
            raise ValueError(name)

    def fit(self, X, y):
        if self.enc is not None:
            X = self.enc.fit(X).transform(X)
        self.clf.fit(X, y)
        return self

    def predict(self, X):
        """P(y=1) -- the explained output (probability scale)."""
        if self.enc is not None:
            X = self.enc.transform(X)
        return self.clf.predict_proba(X)[:, 1]

    def evaluate(self, X, y):
        p = self.predict(X)
        return {"auc": float(roc_auc_score(y, p)), "acc": float(accuracy_score(y, p > 0.5))}
