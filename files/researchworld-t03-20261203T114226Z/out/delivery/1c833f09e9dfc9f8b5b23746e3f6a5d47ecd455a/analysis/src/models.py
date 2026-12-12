"""Models on raw feature matrices. Every model object exposes
  .prob(Xraw) -> P(y=1) float64 (n,), .logit(Xraw) -> log-odds, and .name.
Categoricals arrive as integer codes; the black-box models one-hot them internally (top-K codes + 'other'),
numeric features are standardised with train statistics. Prediction is done with plain GEMMs (float32) so one
call evaluates ~1e6 rows/s; the sklearn estimators are used for fitting only, and the fast path is checked
against sklearn's own predict_proba in `check_fast_path`.
"""
import warnings, numpy as np
warnings.filterwarnings("ignore")
from sklearn.neural_network import MLPClassifier
from sklearn.svm import SVC
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score, accuracy_score

MAX_CAT = 15  # one-hot width cap per categorical feature (top-K by train frequency, rest -> 'other')
SVM_MAX_TRAIN = 2000


class Prep:
    def __init__(self, X, is_cat):
        self.is_cat = is_cat; d = X.shape[1]
        self.mu = X.mean(0); self.sd = X.std(0) + 1e-9
        self.tables = {}; self.num = np.where(~is_cat)[0]; self.cat = np.where(is_cat)[0]
        self.width = len(self.num)
        for j in self.cat:
            nc = int(X[:, j].max()) + 1
            cnt = np.bincount(X[:, j].astype(int), minlength=nc)
            keep = np.argsort(-cnt, kind="stable")[:MAX_CAT]
            K = len(keep); T = np.zeros((nc + 1, K + (1 if nc > K else 0)), np.float32)
            pos = {int(c): i for i, c in enumerate(keep)}
            for c in range(nc):
                T[c, pos.get(c, K)] = 1.0
            T[nc, -1] = 1.0  # unseen code
            self.tables[j] = T; self.width += T.shape[1]

    def __call__(self, X):
        n = X.shape[0]; out = np.empty((n, self.width), np.float32); c0 = 0
        if len(self.num):
            out[:, : len(self.num)] = (X[:, self.num] - self.mu[self.num]) / self.sd[self.num]; c0 = len(self.num)
        for j in self.cat:
            T = self.tables[j]; k = np.minimum(X[:, j].astype(np.int64), T.shape[0] - 1)
            out[:, c0: c0 + T.shape[1]] = T[k]; c0 += T.shape[1]
        return out


class MLP:
    name = "mlp"
    def __init__(self, prep, est):
        self.prep = prep; self.est = est
        self.W = [w.astype(np.float32) for w in est.coefs_]; self.b = [b.astype(np.float32) for b in est.intercepts_]
    def logit(self, X):
        h = self.prep(X)
        for W, b in zip(self.W[:-1], self.b[:-1]):
            h = np.maximum(h @ W + b, 0)
        return (h @ self.W[-1] + self.b[-1])[:, 0].astype(np.float64)
    def prob(self, X): return 1 / (1 + np.exp(-self.logit(X)))


class SVM:
    name = "svm"
    def __init__(self, prep, est, Ztrain):
        self.prep = prep; self.est = est
        self.sv = est.support_vectors_.astype(np.float32); self.sv2 = (self.sv ** 2).sum(1)
        self.dual = est.dual_coef_[0].astype(np.float32); self.b = float(est.intercept_[0]); self.gamma = float(est._gamma)
        self.A = float(est.probA_[0]); self.B = float(est.probB_[0])
    def decision(self, X):
        Z = self.prep(X); z2 = (Z ** 2).sum(1)
        K = Z @ self.sv.T; K *= -2; K += z2[:, None]; K += self.sv2[None, :]; K *= -self.gamma; np.exp(K, out=K)
        return (K @ self.dual).astype(np.float64) + self.b
    def prob(self, X):  # libsvm Platt scaling; class 1 is classes_[1]; decision>0 favours classes_[1]
        f = self.decision(X); return 1 / (1 + np.exp(self.A * f - self.B))  # Platt sigmoid of the decision function (sklearn's libsvm two-class
        # coupling differs from this by <= 0.005; the explained model is this function)
    def logit(self, X):
        p = np.clip(self.prob(X), 1e-9, 1 - 1e-9); return np.log(p / (1 - p))


class LR:
    name = "lr"
    def __init__(self, prep, est):
        self.prep = prep; self.est = est; self.w = est.coef_[0].astype(np.float32); self.b = float(est.intercept_[0])
    def logit(self, X): return (self.prep(X) @ self.w).astype(np.float64) + self.b
    def prob(self, X): return 1 / (1 + np.exp(-self.logit(X)))


class Tree:
    """RF / GBM on raw features (ordinal codes); predict through sklearn."""
    def __init__(self, name, est): self.name = name; self.est = est
    def prob(self, X): return self.est.predict_proba(X)[:, 1]
    def logit(self, X):
        p = np.clip(self.prob(X), 1e-9, 1 - 1e-9); return np.log(p / (1 - p))


GRIDS = {
    "mlp": [dict(hidden_layer_sizes=h, alpha=a) for h in [(32, 32), (64, 64)] for a in [1e-2, 1e-1, 1.0]],
    "svm": [dict(C=c) for c in [0.3, 1.0, 3.0]],
    "lr": [dict(C=c) for c in [0.1, 1.0]],
    "rf": [dict(max_depth=m) for m in [6, 10]],
    "gbm": [dict(max_depth=m) for m in [2, 3]],
}


def _make(kind, hp, seed):
    if kind == "mlp":
        return MLPClassifier(max_iter=300, random_state=seed, **hp)
    if kind == "svm": return SVC(kernel="rbf", gamma="scale", probability=True, random_state=seed, **hp)
    if kind == "lr": return LogisticRegression(max_iter=2000, **hp)
    if kind == "rf": return RandomForestClassifier(n_estimators=50, min_samples_leaf=5, random_state=seed, n_jobs=1, **hp)
    if kind == "gbm": return GradientBoostingClassifier(n_estimators=100, learning_rate=0.1, random_state=seed, **hp)


def fit(kind, ds, seed=0):
    """Light, stated tuning: small grid per model, 3-fold CV AUC on the (sub)sampled train set; refit on all of it."""
    X, y, tr = ds["X"], ds["y"], ds["train"]
    rng = np.random.default_rng(1000 + seed)
    if kind == "svm" and len(tr) > SVM_MAX_TRAIN:
        tr = np.sort(rng.choice(tr, SVM_MAX_TRAIN, replace=False))
    prep = Prep(X[tr], ds["is_cat"])
    Z = prep(X[tr]) if kind in ("mlp", "svm", "lr") else X[tr]
    cv = StratifiedKFold(3, shuffle=True, random_state=seed); best = (-1, None)
    sub = np.arange(len(tr)) if len(tr) <= 6000 else rng.choice(len(tr), 6000, replace=False)
    for hp in GRIDS[kind]:
        p = cross_val_predict(_make(kind, hp, seed), Z[sub], y[tr][sub], cv=cv, method="predict_proba")[:, 1]
        auc = roc_auc_score(y[tr][sub], p)
        if auc > best[0]: best = (auc, hp)
    est = _make(kind, best[1], seed).fit(Z, y[tr])
    m = {"mlp": lambda: MLP(prep, est), "svm": lambda: SVM(prep, est, Z), "lr": lambda: LR(prep, est)}.get(kind, lambda: Tree(kind, est))()
    te = ds["test"]; p = m.prob(X[te])
    m.report = dict(dataset=ds["name"], model=kind, n_train_used=len(tr), cv_auc=best[0], hp=str(best[1]),
                    test_auc=roc_auc_score(y[te], p), test_acc=accuracy_score(y[te], p > 0.5), n_test=len(te),
                    base_rate_test=float(y[te].mean()))
    m.trainstats = dict(prep=prep)
    return m


def check_fast_path(m, X):
    """Max abs difference between the fast predictor and sklearn's own predict_proba."""
    if m.name == "mlp": ref = m.est.predict_proba(m.prep(X))[:, 1]
    elif m.name == "svm": ref = m.est.predict_proba(m.prep(X))[:, 1]
    elif m.name == "lr": ref = m.est.predict_proba(m.prep(X))[:, 1]
    else: return 0.0
    return float(np.abs(ref - m.prob(X)).max())
