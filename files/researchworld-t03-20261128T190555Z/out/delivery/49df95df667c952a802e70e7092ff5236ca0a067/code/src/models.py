"""Models: callables f(X)->P(y=1). Trained inside a sklearn pipeline on raw coded features."""
import numpy as np, warnings
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import xgboost as xgb

warnings.filterwarnings("ignore")


from sklearn.base import BaseEstimator, TransformerMixin


class FastPrep(BaseEstimator, TransformerMixin):
    """Standardize numeric columns, one-hot categorical columns (unknown level -> all zeros); plain numpy, fast."""

    def __init__(self, cat_idx=(), d=0):
        self.cat_idx, self.d = cat_idx, d

    def fit(self, X, y=None):
        X = np.asarray(X, float)
        self.num_ = [i for i in range(X.shape[1]) if i not in set(self.cat_idx)]
        self.mu_ = X[:, self.num_].mean(0); self.sd_ = X[:, self.num_].std(0) + 1e-9
        self.cats_ = [self._levels(X[:, c]) for c in self.cat_idx]
        return self

    @staticmethod
    def _levels(col, min_count=30):
        u, c = np.unique(col, return_counts=True)
        return u[c >= min(min_count, max(2, len(col) // 50))]

    def transform(self, X):
        X = np.asarray(X, float)
        parts = [(X[:, self.num_] - self.mu_) / self.sd_]
        for c, cats in zip(self.cat_idx, self.cats_):
            parts.append((X[:, c:c + 1] == cats[None, :]).astype(float))
        return np.hstack(parts)


def _prep(cat_idx, d):
    return FastPrep(tuple(cat_idx), d)


def fit_model(kind, Xtr, ytr, cat_idx, seed):
    d = Xtr.shape[1]
    if kind == "lr":
        m = make_pipeline(_prep(cat_idx, d), LogisticRegression(max_iter=3000, C=1.0))
    elif kind == "mlp":
        m = make_pipeline(_prep(cat_idx, d), MLPClassifier((64, 64), alpha=1e-3, max_iter=300, early_stopping=True,
                                                            random_state=seed))
    elif kind == "gbdt":
        m = xgb.XGBClassifier(n_estimators=150, learning_rate=0.05, max_depth=4, subsample=0.8, colsample_bytree=0.8,
                              random_state=seed, n_jobs=1, tree_method="hist")
    elif kind == "rf":
        m = RandomForestClassifier(100, min_samples_leaf=3, random_state=seed, n_jobs=1)
    else:
        raise ValueError(kind)
    m.fit(Xtr, ytr)
    return m


def predict_fn(m):
    return lambda A: m.predict_proba(np.asarray(A))[:, 1]
