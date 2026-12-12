"""Pinned source bytes, split membership and field-local preprocessing."""
import hashlib
import json
import os
from pathlib import Path
import urllib.request
import zipfile

import numpy as np
import pandas as pd
from folktables import ACSIncome
from folktables.acs import adult_filter
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SOURCES = {
    'german.data': ('https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data',
                    'b21f3d81db8071257d5ff1deaeba1fd4303b62712e6fcc9715c7a86202cb5871'),
    'csv_pca.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip',
                    'fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882'),
}
GERMAN = ['checking', 'duration', 'credit_history', 'purpose', 'amount', 'savings', 'employment',
          'installment_rate', 'personal_status_sex', 'other_debtors', 'residence_since', 'property',
          'age', 'other_installment', 'housing', 'existing_credits', 'job', 'dependents', 'telephone', 'foreign_worker']
ACS = ['RELSHIPP' if c == 'RELP' else c for c in ACSIncome.features]
NUMERIC = {'german': [1, 4, 7, 10, 12, 15, 17], 'acs': [0, 7]}
SPLIT_SEED = {'german': 417031, 'acs': 418031}
BACKGROUND_SEED = {'german': 417032, 'acs': 418032}


def seed(*tokens):
    # Stable across Python processes/versions; domain separate all scientific streams.
    payload = json.dumps(tokens, separators=(',', ':'), ensure_ascii=True).encode()
    return int.from_bytes(hashlib.blake2b(payload, digest_size=8).digest(), 'little')


def verify(path, expected):
    with path.open('rb') as f:
        sha = hashlib.file_digest(f, 'sha256').hexdigest()
    if sha != expected:
        raise ValueError(f'Unexpected source SHA-256 {path}: {sha}; expected {expected}')


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCES.items():
        path = directory / name
        if not path.exists():
            partial = path.with_suffix('.partial')
            urllib.request.urlretrieve(url, partial)
            verify(partial, digest)
            os.replace(partial, path)
        verify(path, digest)


def load(dataset, directory, ntest_acs=640):
    rng = np.random.default_rng(SPLIT_SEED[dataset])
    if dataset == 'german':
        names = GERMAN
        path = directory / 'german.data'
        verify(path, SOURCES[path.name][1])
        tab = pd.read_csv(path, sep=r'\s+', names=names+['label'], header=None)
        assert set(tab['label']) == {1, 2}
        x = tab[names].copy()
        for j, f in enumerate(names):
            if j not in NUMERIC[dataset]:
                x[f] = x[f].str[1:].astype(int)  # reversible UCI code A<n>, not a model ordinal
        y = (tab['label'].to_numpy() == 2).astype(int)  # 'bad' credit
        id_ = np.asarray([f'uci:{i+1:04d}' for i in range(len(y))])
        records = len(y)
        ix = np.flatnonzero(~x.duplicated(keep='first').to_numpy())
        ix = rng.permutation(ix)
        train, cal, test = ix[:600], ix[600:750], ix[750:1000]
        units = id_
        cohort_info = {'eligible_records': records, 'eligible_covariate_groups': len(ix),
                       'removed_duplicates': records-len(ix)}
    elif dataset == 'acs':
        names = ACS
        path = directory / 'csv_pca.zip'
        verify(path, SOURCES[path.name][1])
        with zipfile.ZipFile(path) as z, z.open('psam_p06.csv') as f:
            tab = pd.read_csv(f, usecols=['SERIALNO', 'SPORDER', 'PWGTP', 'PINCP']+names,
                              dtype={'SERIALNO': str, 'SPORDER': int})
        records = len(tab)
        # 2024 replaces RELP by RELSHIPP. Alias solely for the package's 2018-era
        # feature selector, retaining 2024 native categorical codes without recoding.
        eligible = adult_filter(tab)
        xx, yy, _ = ACSIncome.df_to_pandas(tab.rename(columns={'RELSHIPP': 'RELP'}))
        t = eligible[['SERIALNO', 'SPORDER']].reset_index(drop=True)
        x = xx.rename(columns={'RELP': 'RELSHIPP'})[names]
        y = yy.to_numpy().reshape(-1).astype(int)
        # df_to_pandas resets the index: never use its output index as source row IDs.
        np.testing.assert_array_equal(x.to_numpy(), np.nan_to_num(eligible[names].to_numpy()))
        np.testing.assert_array_equal(y, eligible['PINCP'].to_numpy() > 50000)
        assert len(t) == len(eligible) == len(x)
        units = t['SERIALNO'].to_numpy().astype(str)
        id_ = (t['SERIALNO'] + ':' + t['SPORDER'].astype(str)).to_numpy().astype(str)
        ordered, inv = np.unique(units, return_inverse=True)
        assert len(set(id_)) == len(id_)
        # Random household representative (separate stream; argmin of iid U[0,1]).
        rr = np.random.default_rng(seed('representative', SPLIT_SEED[dataset])).random(len(inv))
        by_unit = np.lexsort((rr, inv))
        first = by_unit[np.r_[True, np.diff(inv[by_unit]) != 0]]
        partition = rng.permutation(len(ordered))
        cal_units, test_units = partition[:250], partition[250:250+ntest_acs]
        cal, test = first[cal_units], first[test_units]
        remaining = ~np.isin(inv, np.r_[cal_units, test_units])
        train = rng.choice(np.flatnonzero(remaining), size=50_000, replace=False)
        gq = eligible['RELSHIPP'].isin((37, 38)).to_numpy()
        cohort_info = {'source_records': records, 'eligible_records': len(y),
                       'eligible_units': len(ordered), 'fit_eligible_records': int(remaining.sum()),
                       'eligible_missingness': {k: int(v) for k, v in eligible[names].isna().sum().items()},
                       'group_quarters_records': {k: int(gq[v].sum()) for k, v in
                                                  {'fit': train, 'cal': cal, 'test': test}.items()}}
    else:
        raise ValueError(dataset)
    pi = np.random.default_rng(seed('timing-pilot', dataset)).choice(train, size=32, replace=False)
    # Pilot cases independent of which background rows are selected, but fit-only.
    bi = np.random.default_rng(BACKGROUND_SEED[dataset]).choice(train, size=32, replace=False)
    partitions = {'fit': train, 'cal': cal, 'test': test, 'pilot': pi, 'background': bi}
    assert not (set(units[train]) & set(units[cal]) or set(units[train]) & set(units[test]) or set(units[cal]) & set(units[test]))
    co = {k: len(v) for k, v in partitions.items()}
    info = {'dataset': dataset, 'fields': names, 'numeric_field_indices_0based': NUMERIC[dataset],
            'positive_class': 'UCI label 2 (bad credit)' if dataset == 'german' else 'PINCP > 50000 (unadjusted)',
            'counts': co, **cohort_info, 'split_seed': SPLIT_SEED[dataset], 'background_seed': BACKGROUND_SEED[dataset]}
    a = x.to_numpy(dtype=np.float64)
    assert np.all(np.isfinite(a))
    return a, y, id_, units, partitions, info


def preprocess(dataset, fit, mlp=False):
    # Retain mapping from every encoded split column to its original field.
    # Scaling numeric columns only for the MLP; nominal codes one-hot, not ordinal.
    steps = []
    for j in range(fit.shape[1]):
        if j in NUMERIC[dataset]:
            transformer = StandardScaler() if mlp else 'passthrough'
        else:
            transformer = OneHotEncoder(sparse_output=False, handle_unknown='infrequent_if_exist',
                                        min_frequency=(0.005 if dataset == 'acs' else None))
        steps.append((f'f{j}', transformer, [j]))
    p = ColumnTransformer(steps, sparse_threshold=0).fit(fit)
    group = np.empty(max(v.stop for v in p.output_indices_.values()), dtype=np.int64)
    for j in range(fit.shape[1]):
        group[p.output_indices_[f'f{j}']] = j
    return p, group


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('source', type=Path)
    args = ap.parse_args()
    fetch(args.source)
