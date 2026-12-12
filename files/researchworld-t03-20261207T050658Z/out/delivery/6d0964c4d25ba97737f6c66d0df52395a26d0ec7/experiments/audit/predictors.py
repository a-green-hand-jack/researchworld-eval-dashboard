"""Fixed classifier recipes and fast raw-logit scores with player-wise transforms."""
from time import perf_counter, process_time

import numpy as np
from scipy import sparse
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .data import CATEGORICAL, FEATURES, seed

MODELS = {'GC': ('LR','GBT'), 'ACS': ('LR','GBT','MLP'), 'PD': ('LR','GBT','MLP')}


class PlayerEncoding:
    def fit(self, x, categorical):
        self.categorical = list(categorical)
        self.numeric = [j for j in range(x.shape[1]) if j not in categorical]
        self.scale = StandardScaler().fit(x[:, self.numeric])
        self.enc = OneHotEncoder(handle_unknown='ignore').fit(x[:, self.categorical]) if categorical else None
        return self

    def transform(self, x):
        scaled = self.scale.transform(x[:, self.numeric])
        if self.enc is None:
            return scaled
        return sparse.hstack([scaled, self.enc.transform(x[:, self.categorical])], format='csr')


class RawPredictor:
    def __init__(self, model, name, encoding):
        self.model, self.name, self.encoding = model, name, encoding
        if name == 'GBT':
            return
        first = model.coef_.T if name == 'LR' else model.coefs_[0]
        num = len(encoding.numeric)
        self.w_num = np.ascontiguousarray(first[:num] / encoding.scale.scale_[:, None])
        self.offset = (-encoding.scale.mean_) @ self.w_num
        self.offset += model.intercept_ if name == 'LR' else model.intercepts_[0]
        self.cat_blocks = []
        if encoding.enc is not None:
            for categories in encoding.enc.categories_:
                # Consecutive integer codes for GC/ACS are raw UCI / PUMS codes, not ordered semantic groups.
                lo = int(categories[0]); hi = int(categories[-1])
                assert np.array_equal(categories, categories.astype(int))
                table = np.zeros((hi-lo+1, first.shape[1]))
                table[categories.astype(int)-lo] = first[num:num+len(categories)]
                self.cat_blocks.append((lo, hi, table))
                num += len(categories)
        assert num == first.shape[0]

    @staticmethod
    def _lookup(x, block):
        lo, hi, table = block
        col = x.astype(np.int64)
        valid = (col >= lo) & (col <= hi)
        out = table[np.clip(col-lo, 0, hi-lo)]
        out[~valid] = 0.
        return out

    def __call__(self, x):
        if self.name == 'GBT':
            return self.model.decision_function(x)
        layer = x[:, self.encoding.numeric] @ self.w_num
        layer += self.offset
        for j, block in zip(self.encoding.categorical, self.cat_blocks):
            layer += self._lookup(x[:, j], block)
        if self.name == 'LR':
            return layer[:, 0]
        for w, b in zip(self.model.coefs_[1:], self.model.intercepts_[1:]):
            np.maximum(layer, 0, out=layer)
            layer = layer @ w + b
        return layer[:, 0]  # strictly pre-sigmoid, no clipping

    def direct(self, x):
        if self.name == 'GBT':
            return self.model.decision_function(x)
        z = self.encoding.transform(x)
        if self.name == 'LR':
            return self.model.decision_function(z)
        for i, (w,b) in enumerate(zip(self.model.coefs_, self.model.intercepts_)):
            z = z @ w + b
            if i + 1 < len(self.model.coefs_):
                z = np.maximum(z, 0)
        return z[:, 0]

    def linear_parts(self, x):
        assert self.name == 'LR'
        out = np.zeros_like(x)
        out[:, self.encoding.numeric] = x[:, self.encoding.numeric] * self.w_num[:, 0]
        for j, block in zip(self.encoding.categorical, self.cat_blocks):
            out[:, j] = self._lookup(x[:, j], block)[:, 0]
        return out


def fit(dataset, name, rows):
    x = rows[list(FEATURES[dataset])].to_numpy()
    y = rows['label'].to_numpy()
    rs = seed(dataset, name, 'fit')
    start = (perf_counter(), process_time())
    enc = None
    if name == 'GBT':
        model = GradientBoostingClassifier(n_estimators=160, learning_rate=.05, max_depth=3,
                                           min_samples_leaf=30 if dataset == 'ACS' else 10,
                                           subsample=.85, random_state=rs)
        z = x
    else:
        enc = PlayerEncoding().fit(x, CATEGORICAL[dataset])
        z = enc.transform(x)
        if name == 'LR':
            model = LogisticRegression(C=1., max_iter=1000, tol=1e-6, random_state=rs)
        elif name == 'MLP':
            model = MLPClassifier(hidden_layer_sizes=(32,16), alpha=.01, learning_rate_init=.002,
                                  batch_size=256 if dataset == 'ACS' else 32,
                                  max_iter=40 if dataset == 'ACS' else 100, tol=1e-5,
                                  n_iter_no_change=10, random_state=rs, early_stopping=False)
        else:
            raise ValueError(name)
    model.fit(z,y)
    assert np.array_equal(model.classes_, [0,1])
    predictor = RawPredictor(model, name, enc)
    return predictor, {'wall_s': perf_counter()-start[0], 'cpu_s': process_time()-start[1],
                       'fit_seed': rs, 'n_train': len(rows), 'positive_train': int(y.sum()),
                       'n_encoded': z.shape[1], 'iterations': np.asarray(getattr(model,'n_iter_',160)).tolist(),
                       'config': model.get_params()}
