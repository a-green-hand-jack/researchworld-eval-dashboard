"""Tabular models with fixed, pre-declared hyper-parameters (no tuning on the explained instances)."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
import xgboost as xgb

MODELS = ["lr", "rf", "xgb", "mlp"]


def make_model(kind, seed):
    if kind == "lr":
        return LogisticRegression(C=1.0, max_iter=2000)
    if kind == "rf":
        return RandomForestClassifier(n_estimators=100, min_samples_leaf=3, n_jobs=1, random_state=seed)
    if kind == "xgb":
        return xgb.XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.8,
                                 colsample_bytree=0.8, n_jobs=1, random_state=seed, tree_method="hist",
                                 verbosity=0)
    if kind == "mlp":
        return MLPClassifier(hidden_layer_sizes=(64, 64), alpha=1e-3, max_iter=300, early_stopping=True,
                             random_state=seed)
    raise ValueError(kind)


def train(kind, Xtr, ytr, seed=0, bootstrap=False):
    """`bootstrap`: fit on a bootstrap resample of the training rows (model-multiplicity variants)."""
    if bootstrap:
        idx = np.random.RandomState(1000 + seed).choice(len(Xtr), len(Xtr), replace=True)
        Xtr, ytr = Xtr[idx], ytr[idx]
    m = make_model(kind, seed)
    m.fit(Xtr, ytr)
    return m


def predict_pos(model, X):
    """Probability of the positive class, float32."""
    return model.predict_proba(X)[:, 1].astype(np.float32)
