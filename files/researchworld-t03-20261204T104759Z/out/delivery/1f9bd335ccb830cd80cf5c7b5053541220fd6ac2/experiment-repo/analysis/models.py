"""Train fixed predictors, with a shared, checked field-local raw prediction function."""
from dataclasses import dataclass
import time
import warnings

import numpy as np
from numba import njit
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from data import NUMERIC, preprocess

MODELS = {'german': ('rf', 'boost'), 'acs': ('rf', 'boost', 'mlp')}
FIT_SEED = {'rf': 153271, 'boost': 153272, 'mlp': 153273}


@njit(cache=True, nogil=True)
def encode(x, ends, scale, offset, lo, lengths, tables, unk):
    out = np.zeros((len(x), ends[-1]), dtype=np.float64)
    for i in range(len(x)):
        for j in range(x.shape[1]):
            if lengths[j] == 0:
                out[i, ends[j]] = (x[i, j] - offset[j]) / scale[j]
            else:
                k = int(x[i, j]) - lo[j]
                idx = tables[j, k] if 0 <= k < lengths[j] else unk[j]
                if idx >= 0:
                    out[i, idx] = 1.0
    return out


@dataclass
class Encoder:
    transformer: object
    group: np.ndarray
    args: tuple

    @classmethod
    def fit(cls, dataset, x, mlp):
        p, group = preprocess(dataset, x, mlp)
        d = x.shape[1]
        starts = np.array([p.output_indices_[f'f{j}'].start for j in range(d)] + [len(group)], dtype=np.int64)
        scale, offset = np.ones(d), np.zeros(d)
        lo, lengths, unk = np.zeros(d, dtype=np.int64), np.zeros(d, dtype=np.int64), np.full(d, -1, dtype=np.int64)
        codes = {}
        for j in range(d):
            t = p.named_transformers_[f'f{j}']
            if j in NUMERIC[dataset]:
                if mlp:
                    scale[j], offset[j] = t.scale_[0], t.mean_[0]
            else:
                cats = t.categories_[0].astype(np.int64)
                lo[j] = cats.min()
                lengths[j] = cats.max() - lo[j] + 1
                arr = np.r_[cats, cats.max()+1].reshape(-1, 1)
                onehot = t.transform(arr)
                active = onehot.sum(axis=1) == 1
                idx = np.where(active, onehot.argmax(axis=1) + starts[j], -1)
                unk[j] = idx[-1]
                codes[j] = (cats, idx[:-1])
        tables = np.broadcast_to(unk[:, None], (d, int(lengths.max()))).copy()
        for j, (cats, idx) in codes.items():
            tables[j, cats-lo[j]] = idx
        obj = cls(p, group, (starts, scale, offset, lo, lengths, tables, unk))
        sample = x[:256]
        np.testing.assert_array_equal(obj(sample), p.transform(sample))
        return obj

    def __call__(self, a):
        return encode(np.ascontiguousarray(a, dtype=np.float64), *self.args)


@dataclass
class Predictor:
    model: object
    encoder: Encoder
    model_name: str
    scale_name: str

    def __call__(self, x):
        return self.score_encoded(self.encoder(x))

    def score_encoded(self, enc):
        if self.model_name == 'rf':
            return self.model.predict_proba(enc)[:, 1]
        if self.model_name == 'boost':
            raw = self.model.decision_function(enc)
            return expit(raw) if self.scale_name == 'probability' else raw
        # Same trained sklearn MLP, but expose a scalar pre-logistic activation.
        for i, (w, b) in enumerate(zip(self.model.coefs_, self.model.intercepts_)):
            enc = enc @ w + b
            if i + 1 < len(self.model.coefs_):
                np.maximum(enc, 0, out=enc)
        return enc[:, 0]

    def setup(self, x, y):
        p = self(x)
        iqr = float(np.quantile(p, .75) - np.quantile(p, .25))
        spread = float(np.ptp(p))
        scale_for_tol = iqr if iqr > 0 else (spread if spread > 0 else 1.0)
        return {'fit_n': len(x), 'fit_label_rate': float(np.mean(y)),
                'fit_score_iqr': iqr, 'tolerance_scale': scale_for_tol,
                'score_name': self.scale_name, 'decision_threshold': self.threshold,
                'encoded_columns': len(self.encoder.group)}

    @property
    def threshold(self):
        return .5 if self.scale_name == 'probability' else 0.0

    def metrics(self, x, y):
        p = self(x)
        return {'n': len(y), 'positive_fraction': float(np.mean(y)),
                'auroc': float(roc_auc_score(y, p)),
                'balanced_accuracy': float(balanced_accuracy_score(y, p > self.threshold))}


def train(dataset, model_name, x, y):
    start = time.perf_counter()
    large = dataset == 'acs'
    rng = FIT_SEED[model_name]
    if model_name == 'rf':
        model = RandomForestClassifier(n_estimators=96, max_depth=9 if large else 8,
                                       max_features=.55, min_samples_leaf=6 if large else 4,
                                       random_state=rng, n_jobs=1)
        score = 'probability'
    elif model_name == 'boost':
        model = HistGradientBoostingClassifier(max_iter=160 if large else 96, learning_rate=.07,
                                              max_leaf_nodes=15, min_samples_leaf=30 if large else 9,
                                              l2_regularization=.7, early_stopping=False,
                                              categorical_features=None, random_state=rng)
        score = 'raw_margin'
    elif model_name == 'mlp':
        model = MLPClassifier(hidden_layer_sizes=(64, 32), activation='relu', solver='adam',
                              early_stopping=True, validation_fraction=.12, max_iter=65,
                              n_iter_no_change=10, batch_size=256, alpha=.003, random_state=rng)
        score = 'raw_margin'
    else:
        raise ValueError(model_name)
    with threadpool_limits(1), warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter('always', ConvergenceWarning)
        pp = Encoder.fit(dataset, x, model_name == 'mlp')
        model.fit(pp(x), y)
    assert list(model.classes_) == [0, 1]
    p = Predictor(model, pp, model_name, score)
    if model_name == 'mlp':
        np.testing.assert_allclose(model.predict_proba(pp(x[:256]))[:, 1], expit(p(x[:256])), rtol=0, atol=1e-13)
    info = p.setup(x, y) | {'fit_seconds_including_preprocess': time.perf_counter()-start,
                           'fit_warnings': [str(w.message) for w in ws], 'params': model.get_params(),
                           'n_iter': getattr(model, 'n_iter_', None)}
    return p, info
