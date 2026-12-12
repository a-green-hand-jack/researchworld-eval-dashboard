"""Fitted scores and a compiled, field-local tree score evaluator."""
import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from numba import njit
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score, balanced_accuracy_score
from threadpoolctl import threadpool_limits

from .data import key

MODEL_NAMES = {'german': ('rf','boost'), 'acs': ('rf','boost','mlp')}
CAST = np.float32


@dataclass
class Encoder:
    fields: list
    categorical: list
    vocab: dict
    center: dict
    scale: dict
    parent: np.ndarray  # output column -> original field
    category: np.ndarray # indicator code, or -2 for continuous column

    @classmethod
    def fit(cls, frame, fields, categorical, min_count):
        vocab, center, scale, parent, category = {},{},{},[],[]
        for j, name in enumerate(fields):
            if j in categorical:
                counts = frame[name].value_counts()
                kept = sorted((v for v,c in counts.items() if c>=min_count), key=lambda v:(-counts[v],v))[:96]
                vocab[j] = {v:c for c,v in enumerate(sorted(kept))}
                parent += [j]*len(kept)
                category += list(range(len(kept)))
            else:
                arr = frame[name].to_numpy(dtype=np.float64)
                center[j] = np.median(arr)
                sd = np.std(arr)
                scale[j] = sd if sd > 0 else 1.0
                parent.append(j)
                category.append(-2)
        return cls(fields, categorical, vocab, center, scale, np.array(parent,dtype=np.int32), np.array(category,dtype=np.int32))

    def fields_array(self, frame):
        out = np.empty((len(frame),len(self.fields)),dtype=CAST)
        for j, name in enumerate(self.fields):
            if j in self.categorical:
                out[:,j] = frame[name].map(self.vocab[j]).fillna(-1).to_numpy(dtype=CAST)
            else:
                out[:,j] = (frame[name].to_numpy(dtype=np.float64)-self.center[j])/self.scale[j]
        return out

    def expand(self, small):
        return expand_encoded(np.ascontiguousarray(small,dtype=CAST),self.parent,self.category)


@njit(cache=True)
def expand_encoded(x, parent, category):
    out = np.empty((len(x), len(parent)), dtype=np.float32)
    for i in range(len(x)):
        for j in range(len(parent)):
            v = x[i,parent[j]]
            out[i,j] = v if category[j] == -2 else np.float32(v == category[j])
    return out


@njit(cache=True, inline='always')
def goes_left(v, code, threshold, missing_left):
    if code != -2:
        v = np.float32(v == code)
    return missing_left if np.isnan(v) else v <= threshold


@njit(cache=True)
def tree_predict(x, offset, roots, field, code, threshold, missing_left, left, right, leaf, scale):
    out = np.empty(len(x),dtype=np.float64)
    for i in range(len(x)):
        s = 0.0
        for root in roots:
            node = root
            while field[node] >= 0:
                j = field[node]
                if goes_left(x[i,j],code[node],threshold[node],missing_left[node]):
                    node = left[node]
                else:
                    node = right[node]
            s += leaf[node]
        out[i] = offset + scale*s
    return out


@dataclass
class Score:
    name: str
    model: object
    encoder: Encoder
    trees: tuple | None
    transform: str = 'own'

    def native(self, x):
        expanded = self.encoder.expand(x)
        if self.name == 'rf':
            return self.model.predict_proba(expanded)[:,1]
        if self.name == 'boost':
            z = self.model.decision_function(expanded)
            return expit(z) if self.transform == 'probability' else z
        if self.name == 'mlp':
            return self.model.predict_proba(expanded)[:,1]
        raise ValueError(self.name)

    def __call__(self, x):
        if self.trees is not None:
            scores = tree_predict(np.ascontiguousarray(x,dtype=CAST), *self.trees)
            return expit(scores) if self.transform=='probability' else scores
        # Read the fitted affine/ReLU network in float64 to make the raw-score
        # game stable to request and hybrid batch shape; weights are unchanged.
        z = self.encoder.expand(x).astype(np.float64)
        for w,b in zip(self.model.coefs_[:-1],self.model.intercepts_[:-1]):
            z = z @ w + b
            np.maximum(z,0,out=z)
        return (z @ self.model.coefs_[-1] + self.model.intercepts_[-1]).reshape(-1).astype(np.float64)

    @property
    def threshold(self):
        return .5 if self.name=='rf' or self.transform=='probability' else 0.0


def export(model, name, enc):
    if name == 'mlp': return None
    roots, fields, codes, thresholds, missing_left, left, right, leaf = [], [], [], [], [], [], [], []
    if name == 'rf':
        assert np.array_equal(model.classes_,[0,1])
        base, scale = 0.0, 1/len(model.estimators_)
        for est in model.estimators_:
            t = est.tree_
            r = len(fields)
            roots.append(r)
            for p in range(t.node_count):
                col = t.feature[p]
                if col < 0:
                    fields.append(-1); codes.append(-2)
                    counts = t.value[p,0]
                    leaf.append(counts[1]/np.sum(counts))
                else:
                    fields.append(enc.parent[col]); codes.append(enc.category[col]); leaf.append(0.)
                thresholds.append(t.threshold[p]); missing_left.append(t.missing_go_to_left[p]); left.append(r+t.children_left[p]); right.append(r+t.children_right[p])
    elif name == 'boost':
        # sklearn HGB binary baseline plus shrunk values already stored in each tree.
        assert np.array_equal(model.classes_,[0,1]) and all(len(t)==1 for t in model._predictors)
        base, scale = float(model._baseline_prediction.item()), 1.0
        for (pred,) in model._predictors:
            r = len(fields)
            roots.append(r)
            for node in pred.nodes:
                col = node['feature_idx']
                if node['is_leaf']:
                    fields.append(-1); codes.append(-2)
                else:
                    assert not node['is_categorical']
                    fields.append(enc.parent[col]); codes.append(enc.category[col])
                leaf.append(node['value']); thresholds.append(node['num_threshold']); missing_left.append(node['missing_go_to_left'])
                left.append(r+node['left']); right.append(r+node['right'])
    else:
        raise ValueError(name)
    return (base, np.array(roots,np.int32), np.array(fields,np.int32), np.array(codes,np.int32), np.array(thresholds,np.float64),
            np.array(missing_left,np.bool_), np.array(left,np.int32), np.array(right,np.int32), np.array(leaf,np.float64), scale)


def train(out, dataset):
    info = json.loads((out/f'{dataset}_data_manifest.json').read_text())
    frame = pd.read_parquet(out/f'{dataset}_data.parquet').set_index('id')
    a = pd.read_parquet(out/f'{dataset}_assignments.parquet')
    fit_ids = list(a.loc[a.split=='fit','id'])
    df = frame.loc[fit_ids]
    enc = Encoder.fit(df,info['fields'], info['categorical_field_indices'],min_count=(1 if dataset=='german' else 100))
    x = enc.fields_array(df); X = enc.expand(x); y = df.y.to_numpy()
    records = {}
    for name in MODEL_NAMES[dataset]:
        seed = key('fit-model',dataset,name) % 2**32
        if name=='rf':
            model = RandomForestClassifier(n_estimators=96, max_depth=8, min_samples_leaf=3, max_features='sqrt', n_jobs=1, random_state=seed)
        elif name=='boost':
            model = HistGradientBoostingClassifier(max_iter=160,max_leaf_nodes=15,max_depth=5,min_samples_leaf=(12 if dataset=='german' else 32),
                                                   categorical_features=None, learning_rate=.075, l2_regularization=.2,early_stopping=False,random_state=seed)
        else:
            model = MLPClassifier(hidden_layer_sizes=(64,32),activation='relu',solver='adam',alpha=.001,learning_rate_init=.001,
                                  batch_size=256,early_stopping=True,validation_fraction=.1,n_iter_no_change=8,max_iter=100,random_state=seed)
        wall,cpu = time.perf_counter(),time.process_time()
        model.fit(X,y)
        fit_wall,fit_cpu = time.perf_counter()-wall, time.process_time()-cpu
        score = Score(name,model,enc,export(model,name,enc))
        with threadpool_limits(limits=1):
            scores = np.concatenate([score(chunk) for chunk in np.array_split(x,max(1,len(x)//4096))])
        iqr = float(np.diff(np.quantile(scores,[.25,.75]))[0])
        # IQR can vanish for a discrete/constant predictor; fall back to train SD, then 1 score unit.
        sd = float(np.std(scores))
        scale = iqr if iqr>0 else (sd if sd>0 else 1.0)
        records[name] = dict(fit_seconds=fit_wall,fit_cpu_seconds=fit_cpu,encoded_columns=X.shape[1],class_order=list(map(int,model.classes_)),
                             training_score_iqr=iqr,training_score_sd=sd,analysis_scale=scale,seed=seed,params=model.get_params(),
                             fitted_iterations=getattr(model,'n_iter_',None), tree_count=None if score.trees is None else len(score.trees[1]),
                             tree_nodes=None if score.trees is None else len(score.trees[2]), positive_rate=float(y.mean()))
        if dataset=='acs' and name=='boost':
            probability = expit(scores)
            iqr_p = float(np.diff(np.quantile(probability,[.25,.75]))[0]); sd_p = float(probability.std())
            records[name]['probability_scale'] = iqr_p if iqr_p>0 else (sd_p if sd_p>0 else 1.0)
        joblib.dump(score, out/f'{dataset}_{name}.joblib',compress=3)
        print(dataset,name,round(fit_wall,3),'s',flush=True)
    (out/f'{dataset}_fits.json').write_text(json.dumps(records,indent=2)+'\n')


def load(out,dataset,name):
    base = 'boost' if name=='boost_probability' else name
    score = joblib.load(out/f'{dataset}_{base}.joblib')
    if name=='boost_probability':
        score.transform = 'probability'
    return score


def predictive_performance(score, x, y):
    s = score(x)
    return {'n':len(x), 'positive_n':int(np.sum(y)), 'auroc':float(roc_auc_score(y,s)),
            'balanced_accuracy':float(balanced_accuracy_score(y,s>=score.threshold)), 'threshold':score.threshold}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--work',type=Path,default=Path('work'))
    cli.add_argument('--dataset',choices=MODEL_NAMES,required=True)
    args=cli.parse_args()
    with threadpool_limits(limits=1): train(args.work,args.dataset)

if __name__=='__main__':
    # Pickled encoder/score classes must retain their importable module name.
    from shapstudy.models import main as run
    run()
