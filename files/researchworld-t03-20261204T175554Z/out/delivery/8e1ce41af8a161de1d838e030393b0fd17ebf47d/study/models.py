"""Frozen binary predictors, exact reference engines, and uncached coalition oracles."""
from dataclasses import dataclass
from functools import lru_cache
from time import perf_counter

import numpy as np
from numba import njit
import shap
from sklearn.compose import ColumnTransformer
from sklearn.metrics import log_loss
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from xgboost import XGBClassifier

from estimators import exact_from_values, indicators, shapley_weights


@dataclass
class Booster:
    model: XGBClassifier

    def predict(self, x):
        return self.model.predict(np.ascontiguousarray(x, dtype=np.float32), output_margin=True).astype(float)

    def oracle(self, x, bg, masks):
        # Chunking bounds peak hybrid matrix size. Count model calls separately
        # from coalition cap; endpoints are also cached by the deployment driver.
        n, d = len(bg), len(x)
        out = np.empty(len(masks))
        for a in range(0,len(masks),max(1,32768//n)):
            end = a + max(1,32768//n)
            z = indicators(masks[a:end], d)
            hybrid = np.where(z[:,None,:], x, bg)
            out[a:end] = self.predict(hybrid.reshape(-1,d)).reshape(-1,n).mean(axis=1)
        return out

    def explainer(self, bg):
        return shap.TreeExplainer(self.model, data=bg, model_output='raw', feature_perturbation='interventional')


@dataclass
class Neural:
    pre: ColumnTransformer
    groups: list
    w: np.ndarray
    b: np.ndarray
    o: np.ndarray
    b_out: float

    def encode(self, x):
        return self.pre.transform(x).astype(float, copy=False)

    def predict(self, x):
        return np.maximum(self.encode(x) @ self.w + self.b, 0) @ self.o + self.b_out

    def prepare(self, x, bg):
        xx, zz = np.split(self.encode(np.vstack([x,bg])), [1])
        # A single feature corresponds to all encoded columns in its block.
        diff = np.stack([(xx[:,sl]-zz[:,sl]) @ self.w[sl] for sl in self.groups], axis=1)
        return zz@self.w + self.b, np.ascontiguousarray(diff)

    def oracle(self, x, bg, masks):
        h, delta = self.prepare(x, bg)
        n, d, hidden = delta.shape
        mul = np.ascontiguousarray(delta.transpose(1,0,2)).reshape(d,n*hidden)
        out = np.empty(len(masks))
        step = max(1, 500_000//(n*hidden))
        for a in range(0,len(masks),step):
            z = indicators(masks[a:a+step], d).astype(float)
            scores = (z @ mul).reshape(-1,n,hidden)
            scores += h
            np.maximum(scores, 0, out=scores)
            out[a:a+step] = (scores @ self.o).mean(axis=1) + self.b_out
        return out

    def donor_reference(self, x, bg, masks):
        """Exact Shapley by linearity in donors, with inactive players removed.

        Also supply the raw mean score at any requested masks from the primary
        donor tables; reusing the reference computations does not change what
        a query would return. Independent uncached timing uses oracle().
        """
        h, delta = self.prepare(x, bg)
        d = len(x)
        ref = np.zeros(d)
        values = np.zeros(len(masks))
        n_evals = 0
        for row, base_h, effect in zip(bg,h,delta):
            active = np.flatnonzero(x != row).astype(np.int32)
            v = _gray_neural(base_h, effect[active], self.o)
            n_evals += len(v)
            values += _project_values(masks, active, v)
            if len(active):
                ref[active] += _reference(v, bitcounts(len(active)), shapley_weights(len(active)))
        return ref/len(bg), values/len(bg) + self.b_out, n_evals


@njit(cache=True)
def _gray_neural(base_h, effect, out):
    d, hidden = effect.shape
    v = np.empty(1 << d)
    work = base_h.copy()
    last = 0
    for i in range(len(v)):
        g = i ^ (i >> 1)
        if i:
            flip = g ^ last
            j = 0
            while flip >> j != 1:
                j += 1
            step = 1. if g & flip else -1.
            for k in range(hidden):
                work[k] += step*effect[j,k]
        total = 0.
        for k in range(hidden):
            total += max(work[k],0.)*out[k]
        v[g] = total
        last = g
    return v


@njit(cache=True)
def _project_values(masks, active, v):
    out = np.empty(len(masks))
    for i, mask in enumerate(masks):
        z = 0
        for j, k in enumerate(active):
            z |= ((mask >> k) & 1) << j
        out[i] = v[z]
    return out


@lru_cache(None)
def bitcounts(d):
    return np.bitwise_count(np.arange(1 << d, dtype=np.uint32))


@njit(cache=True)
def _reference(values, count, w):
    out = np.zeros(len(w))
    for j in range(len(w)):
        b = 1 << j
        val = 0.
        for start in range(0,len(values),2*b):
            for mask in range(start,start+b):
                val += w[count[mask]] * (values[mask|b]-values[mask])
        out[j] = val
    return out


def fit_tree(x, y, train, val, seed):
    model = XGBClassifier(n_estimators=350, max_depth=4, learning_rate=.06, min_child_weight=3,
                          subsample=.9, colsample_bytree=.9, reg_lambda=2.,
                          tree_method='hist', eval_metric='logloss', early_stopping_rounds=25,
                          random_state=seed, n_jobs=1)
    model.fit(x[train],y[train],eval_set=[(x[val],y[val])],verbose=False)
    return Booster(model), {'rounds':model.best_iteration+1, 'val_log_loss':model.best_score}


def fit_neural(x, y, train, val, cat, seed):
    d = x.shape[1]
    num = sorted(set(range(d))-set(cat))
    pre = ColumnTransformer([('num', StandardScaler(), num),
                             ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False,
                                                   dtype=np.float32), cat)], verbose_feature_names_out=False)
    a = pre.fit_transform(x[train])
    b = pre.transform(x[val])
    groups = [None] * d
    for i,j in enumerate(num):
        groups[j] = slice(i, i+1)
    k = len(num)
    if cat:
        for j, levels in zip(cat,pre.named_transformers_['cat'].categories_):
            groups[j] = slice(k,k+len(levels))
            k += len(levels)
    assert k == a.shape[1]
    net = MLPClassifier(hidden_layer_sizes=(48,), activation='relu', solver='adam',
                        alpha=.01, batch_size=128, learning_rate_init=.001,
                        random_state=np.random.RandomState(seed))
    best = np.inf
    for epoch in range(1,121):
        net.partial_fit(a,y[train],classes=[0,1])
        loss = log_loss(y[val],net.predict_proba(b),labels=[0,1])
        if loss < best - 1e-4:
            best = loss
            best_epoch = epoch
            coef = [v.astype(float) for v in net.coefs_]
            intercept = [v.astype(float) for v in net.intercepts_]
        elif epoch - best_epoch >= 12:
            break
    return Neural(pre,groups,coef[0],intercept[0],coef[1].ravel(),float(intercept[1][0])), {
        'epochs':best_epoch, 'val_log_loss':best, 'encoded_columns':k}


def check_tree_reference(model, x, bg, ref):
    """Independent direct enumeration for selected instances; works at d=20
    by using the dummy property separately for each donor."""
    if len(x) <= 10:
        values = model.oracle(x,bg,np.arange(1 << len(x),dtype=np.int32))
        return np.max(np.abs(exact_from_values(values)-ref))
    phi = np.zeros(len(x))
    for b in bg:
        j = np.flatnonzero(b != x)
        if len(j):
            present = indicators(np.arange(1 << len(j),dtype=np.int32),len(j))
            values = np.empty(len(present))
            for k in range(0,len(present),32768):
                p = present[k:k+32768]
                hybrid = np.broadcast_to(b,(len(p),len(x))).copy()
                hybrid[:,j] = np.where(p,x[j],b[j])
                values[k:k+32768] = model.predict(hybrid)
            phi[j] += exact_from_values(values)
    return np.max(np.abs(phi/len(bg)-ref))


def check_neural_reference(model, x, bg, primary_ref):
    d = len(x)
    if d <= 10:
        v = model.oracle(x,bg,np.arange(1<<d,dtype=np.int32))
        return float(np.max(np.abs(exact_from_values(v)-primary_ref)))
    # Independent full-game check on a single actual donor and 2^20 raw hybrids.
    # Use the direct masked first layer, not the Gray recurrence or projection.
    only = bg[:1]
    phi, _, _ = model.donor_reference(x,only,np.array([],np.int32))
    all_v = model.oracle(x,only,np.arange(1<<d,dtype=np.int32))
    return np.max(np.abs(exact_from_values(all_v)-phi))


def latency(model, x, bg, plan_fn, iterations, seed, exact_explainer=None):
    """Uncached per-row deployment benchmark, training and background setup excluded."""
    from estimators import solve
    rng = np.random.default_rng(seed)
    v0 = model.predict(bg).mean()
    output = []
    # Execute one warm-up; clock planning, making values, and the fit together.
    for i in range(iterations+1):
        t = perf_counter()
        if exact_explainer is None:
            plan = plan_fn(rng)
            u, ind = np.unique(plan.masks,return_inverse=True)
            v1 = model.predict(x[None,:])[0]
            v = model.oracle(x,bg,u)[ind]
            solve(plan,v,v0,v1,len(x))
        else:
            exact_explainer.shap_values(x[None,:],check_additivity=False)
        if i:
            output.append(perf_counter()-t)
    return output
