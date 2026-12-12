"""Fetch, verify, split, and fit once. Auspices: public UCI and Census data."""

import argparse
import hashlib
import json
import shutil
import time
import urllib.request
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from folktables import ACSIncome
from folktables.acs import adult_filter
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from audit.config import ASSETS, B, FEATURES, MODELS, rng, seed32


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verified(assets, name, download):
    url, expected = ASSETS[name]
    path = assets / name
    if not path.exists() and download:
        part = path.with_suffix('.part')
        with urllib.request.urlopen(url, timeout=120) as response, open(part, 'wb') as out:
            shutil.copyfileobj(response, out)
        if digest(part) != expected:
            raise ValueError(f'source changed: {name}')
        part.replace(path)
    if digest(path) != expected:
        raise ValueError(f'bad SHA-256: {path}')
    return path


def germandata(assets):
    dataset = 'german'
    with zipfile.ZipFile(verified(assets, 'german.zip', False)) as z:
        with z.open('german.data') as f:
            df = pd.read_csv(f, sep=r'\s+', names=(*FEATURES[dataset], 'class'))
    order = rng('split', dataset).permutation(len(df))
    test, pilot, train = order[:200], order[200:220], order[220:]
    cat = np.flatnonzero(np.asarray([not pd.api.types.is_numeric_dtype(df[f])
                                     for f in FEATURES[dataset]]))
    enc = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1, dtype=np.float32)
    raw = df[list(FEATURES[dataset])].to_numpy()
    X = raw.copy()
    X[:, cat] = enc.fit(raw[train][:, cat]).transform(raw[:, cat])
    group = np.arange(len(df))
    return (X.astype(np.float32), (df['class'] == 2).to_numpy(dtype=np.int8),
            train, test, test, pilot, group,
            {'raw_rows': len(df), 'feature_categories': {FEATURES[dataset][i]: vocab.tolist()
                                                        for i, vocab in zip(cat, enc.categories_)}})


def acsdata(assets):
    dataset = 'acs'
    cols = [*FEATURES[dataset], 'PINCP', 'PWGTP', 'SERIALNO', 'SPORDER']
    with zipfile.ZipFile(verified(assets, 'acs2018ca.zip', False)) as z:
        with z.open('psam_p06.csv') as f:
            df = pd.read_csv(f, usecols=cols, dtype={'SERIALNO': 'str'})
    raw_rows = len(df)
    keep = adult_filter(df)
    X, y, _ = ACSIncome.df_to_numpy(df)
    assert tuple(ACSIncome.features) == FEATURES[dataset]
    assert len(X) == len(keep) and np.isfinite(X).all() and not keep['SERIALNO'].isna().any()
    groups, group = np.unique(keep['SERIALNO'].to_numpy(), return_inverse=True)
    order = rng('split', dataset).permutation(len(groups))
    n_hold = len(groups) // 5
    eval_groups = order[:n_hold]
    train, hold = map(np.flatnonzero, (~np.isin(group, eval_groups), np.isin(group, eval_groups)))
    # Sample 300 distinct held-out household IDs uniformly, then one eligible person uniformly per ID.
    # The next 20 households are disjoint engineering cases; predictive metrics exclude these households.
    target, probe = eval_groups[:300], eval_groups[300:320]
    person = rng('people', dataset)
    def draw(group_ids):
        return np.array([person.choice(np.flatnonzero(group == g)) for g in group_ids])
    test, pilot = draw(target), draw(probe)
    hold = hold[~np.isin(group[hold], probe)]
    assert not np.intersect1d(group[train], group[hold]).size and len(np.unique(group[test])) == len(test)
    return (X.astype(np.float32), y.astype(np.int8), train, hold, test, pilot, group,
            {'raw_rows': raw_rows, 'eligible_households': len(groups),
             'hold_households_excluding_pilot': len(np.unique(group[hold])),
             'raw_person_indices': keep.index.to_numpy(dtype=np.int64)})


def build(cell):
    dataset, kind = cell.split('-')
    rs = seed32('fit', cell)
    if kind == 'rf':
        return RandomForestClassifier(n_estimators=128, max_features='sqrt',
                                      max_depth=7 if dataset == 'german' else 8,
                                      min_samples_leaf=4 if dataset == 'german' else 12,
                                      n_jobs=1, random_state=rs)
    if kind == 'boost':
        return GradientBoostingClassifier(n_estimators=150, max_depth=3, init='zero',
                                          min_samples_leaf=4 if dataset == 'german' else 12,
                                          learning_rate=.07, random_state=rs)
    prep = ColumnTransformer([('scaled', StandardScaler(), [0, 2, 7]),
                              ('categorical', OneHotEncoder(handle_unknown='ignore', min_frequency=20),
                               [1, 3, 4, 5, 6, 8, 9])], sparse_threshold=1)
    # Double precision for this probability predictor; this applies to every masking and audit path.
    return make_pipeline(prep, MLPClassifier(hidden_layer_sizes=(64, 32), alpha=.0001,
                                           batch_size=256, learning_rate_init=.001,
                                           max_iter=50, n_iter_no_change=6, tol=1e-4,
                                           random_state=rs))


def prepare(assets, out):
    out.mkdir(parents=True, exist_ok=False)
    with threadpool_limits(1):
        for dataset, reader in [('german', germandata), ('acs', acsdata)]:
            X, y, train, hold, test, pilot, groups, meta = reader(assets)
            raw_ids = meta.pop('raw_person_indices', np.arange(len(X)))
            bg = rng('background', dataset).choice(train, size=B, replace=False)
            np.savez(out / f'{dataset}.npz', X=X, y=y, train=train, hold=hold,
                     test=test, pilot=pilot, bg=bg, raw_ids=raw_ids, groups=groups)
            meta.update(eligible_rows=len(X), n_train=len(train), n_pred_test=len(hold),
                        n_test=len(test), n_engineering=len(pilot), n_bg=len(bg),
                        test_positive=int(y[test].sum()), train_positive=int(y[train].sum()),
                        predictive_positive=int(y[hold].sum()),
                        train_households=int(len(np.unique(groups[train]))),
                        n_feature_duplicates=int(len(X) - np.unique(X, axis=0).shape[0]),
                        score_case_rows=raw_ids[test].tolist(), background_rows=raw_ids[bg].tolist())
            (out / f'{dataset}.json').write_text(json.dumps(meta, indent=2) + '\n')
            print(dataset, {k: v for k, v in meta.items() if isinstance(v, int)}, flush=True)
            for cell in MODELS:
                if not cell.startswith(dataset):
                    continue
                model = build(cell)
                start = time.monotonic(), time.process_time()
                xf = X if not cell.endswith('mlp') else X.astype(np.float64)
                model.fit(xf[train], y[train])
                wall, cpu = time.monotonic() - start[0], time.process_time() - start[1]
                p = model.predict_proba(xf[hold])[:, 1]
                fit = dict(cell=cell, n_train=len(train), n_pred_test=len(hold), fit_wall_s=wall,
                           fit_cpu_s=cpu, roc_auc=roc_auc_score(y[hold], p),
                           accuracy=accuracy_score(y[hold], p > .5),
                           average_precision=average_precision_score(y[hold], p),
                           brier=brier_score_loss(y[hold], p), model_seed=seed32('fit', cell),
                           score='positive-class raw margin' if cell.endswith('boost') else 'positive-class probability')
                if cell.endswith('mlp'):
                    fit.update(mlp_n_iter=int(model[-1].n_iter_), mlp_final_loss=model[-1].loss_)
                joblib.dump(model, out / f'{cell}.joblib', compress=3)
                (out / f'{cell}.json').write_text(json.dumps(fit, indent=2) + '\n')
                print(fit, flush=True)
    (out / 'COMPLETE').touch()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=('fetch', 'prepare'))
    p.add_argument('--assets', type=Path, required=True)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.stage == 'fetch':
        a.assets.mkdir(parents=True, exist_ok=True)
        for name in ASSETS:
            print(verified(a.assets, name, True))
    else:
        if a.out is None:
            p.error('prepare requires --out')
        prepare(a.assets, a.out)


if __name__ == '__main__':
    main()
