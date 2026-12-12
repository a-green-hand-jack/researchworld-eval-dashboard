"""Fetch verified public inputs; keep groups aligned with source fields."""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.io import arff
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SOURCES = {
    'german': ('german.zip', 'https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip',
               'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'acs': ('acs_ca_2024.zip', 'https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip',
            'fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882'),
    'pima': ('pima.arff', 'https://api.openml.org/data/v1/download/37',
             '4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40'),
}
GERMAN = ('checking', 'duration', 'credit_history', 'purpose', 'credit_amount',
          'savings', 'employment', 'installment_rate', 'personal_status_sex',
          'other_debtors', 'residence_since', 'property', 'age', 'other_installments',
          'housing', 'existing_credits', 'job', 'dependents', 'telephone', 'foreign_worker')
ACS = ('AGEP', 'COW', 'SCHL', 'MAR', 'OCCP', 'POBP', 'RELSHIPP', 'WKHP', 'SEX', 'RAC1P')
SPLIT_SEED = 2301
FIT_SUBSAMPLE_SEED = 2302
AUDIT_SEED = 2303
BACKGROUND_SEED = 2304
PANEL_SEED = 2305
TRAIN_SEED = 2306
AUDIT_N = 192
PANELS_N = 48
PANEL_SIZES = np.array([16, 32, 64])
PANEL_REPEATS = 4
B_SIZE = 32


def raw_path(root: Path, dataset: str, download: bool = False) -> Path:
    filename, url, digest = SOURCES[dataset]
    p = root / filename
    if download and not p.exists():
        root.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.partial')
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(p)
    with p.open('rb') as f:
        actual = hashlib.file_digest(f, 'sha256').hexdigest()
    if actual != digest:
        raise ValueError(f'{p}: SHA-256 {actual}, expected {digest}')
    return p


def load(root: Path, dataset: str):
    p = raw_path(root, dataset)
    if dataset == 'german':
        with ZipFile(p) as z, z.open('german.data') as f:
            frame = pd.read_csv(f, header=None, sep=r'\s+', names=[*GERMAN, 'label'])
        cat = tuple(c for c in GERMAN if frame[c].dtype == 'str')
        for c in cat:
            frame[c] = frame[c].str[1:].astype(int)
        return frame[list(GERMAN)], (frame['label'] == 2).to_numpy(np.uint8), cat, len(frame), None
    if dataset == 'acs':
        with ZipFile(p) as z, z.open('psam_p06.csv') as f:
            frame = pd.read_csv(f, usecols=[*ACS, 'PINCP', 'PWGTP', 'SERIALNO'])
        raw_n = len(frame)
        # folktables 0.0.12 ACSIncome inclusion/target; modern PUMS has RELSHIPP, not RELP.
        keep = (frame.AGEP > 16) & (frame.PINCP > 100) & (frame.WKHP > 0) & (frame.PWGTP >= 1)
        frame = frame.loc[keep]
        cat = tuple(c for c in ACS if c not in ('AGEP', 'WKHP', 'SCHL'))
        return frame[list(ACS)], (frame.PINCP > 50000).to_numpy(np.uint8), cat, raw_n, frame.SERIALNO.to_numpy()
    values, meta = arff.loadarff(p)
    frame = pd.DataFrame(values)
    # Zero is an implausible measurement for these fields. Median imputation is train-only.
    for c in ('plas', 'pres', 'skin', 'insu', 'mass'):
        frame[c] = frame[c].mask(frame[c] == 0)
    return frame.drop(columns='class'), (frame['class'] == b'tested_positive').to_numpy(np.uint8), (), len(frame), None


def encode(x_fit, x_test, categorical, frequency):
    fit_parts, test_parts, group = [], [], []
    for j, c in enumerate(x_fit.columns):
        tr, te = x_fit[[c]].to_numpy(), x_test[[c]].to_numpy()
        if c in categorical:
            enc = OneHotEncoder(sparse_output=False, dtype=np.float32,
                                min_frequency=frequency, handle_unknown='infrequent_if_exist')
            a, b = enc.fit_transform(tr), enc.transform(te)
        else:
            med = np.nanmedian(tr)
            tr, te = (np.where(np.isnan(v), med, v) for v in (tr, te))
            enc = StandardScaler()
            a, b = enc.fit_transform(tr), enc.transform(te)
        fit_parts.append(a)
        test_parts.append(b)
        group.extend([j] * a.shape[1])
    return (np.ascontiguousarray(np.column_stack(fit_parts), dtype=np.float32),
            np.ascontiguousarray(np.column_stack(test_parts), dtype=np.float32),
            np.asarray(group, dtype=np.int32))


def prepare(root: Path, dataset: str):
    x, y, cat, raw_n, household = load(root, dataset)
    if household is None:
        fit, test = train_test_split(np.arange(len(y)), test_size=.25, stratify=y, random_state=SPLIT_SEED)
    else:
        fit, test = next(GroupShuffleSplit(n_splits=1, test_size=.25, random_state=SPLIT_SEED)
                         .split(np.arange(len(y)), groups=household))
        fit = np.random.default_rng(FIT_SUBSAMPLE_SEED).choice(fit, 40000, replace=False)
    # For a given dataset, identical sampled records across models, budgets and estimators.
    order = np.random.default_rng(AUDIT_SEED).permutation(len(test))
    if household is not None:
        # Retain only the first sampled person in each household to avoid duplicate
        # household units in case-wise uncertainty. No survey-weighted inference.
        _, first = np.unique(household[test[order]], return_index=True)
        order = order[np.sort(first)]
    audit = order[:AUDIT_N]
    b = np.random.default_rng(BACKGROUND_SEED).choice(len(fit), B_SIZE, replace=False)
    panel_rng = np.random.default_rng(PANEL_SEED)
    panels = np.array([panel_rng.choice(len(fit), int(PANEL_SIZES[-1]), replace=False)
                       for _ in range(PANEL_REPEATS)])
    tr, te, group = encode(x.iloc[fit], x.iloc[test], cat, .005 if dataset == 'acs' else None)
    return dict(tr=tr, te=te, group=group, y_fit=y[fit], y_test=y[test],
                audit=audit, b=b, panels=panels, feature=np.array(x.columns, dtype=str),
                test_id=x.index.to_numpy()[test], fit_id=x.index.to_numpy()[fit],
                n_raw=raw_n, n_filtered=len(y), n_test=len(test), n_fit=len(fit),
                p_fit=float(y[fit].mean()), p_test=float(y[test].mean()))


def classifier(name):
    if name == 'forest':
        return RandomForestClassifier(n_estimators=128, max_depth=12, min_samples_leaf=5,
                                      max_features='sqrt', random_state=TRAIN_SEED, n_jobs=1)
    if name == 'mlp':
        return MLPClassifier(hidden_layer_sizes=(64, 32), alpha=.001, learning_rate_init=.001,
                             early_stopping=True, n_iter_no_change=15, max_iter=300,
                             validation_fraction=.15, random_state=TRAIN_SEED)
    raise ValueError(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--dataset', choices=[*SOURCES, 'all'], default='all')
    args = parser.parse_args()
    for dataset in (SOURCES if args.dataset == 'all' else [args.dataset]):
        print(json.dumps(dict(dataset=dataset, path=str(raw_path(args.raw, dataset, download=True)),
                              sha256=SOURCES[dataset][2])))


if __name__ == '__main__':
    main()
