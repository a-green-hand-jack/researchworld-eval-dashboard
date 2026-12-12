"""Pin public inputs, assign outcome-blind group splits, and materialize isolated files."""
import argparse
import hashlib
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from folktables import ACSIncome
from scipy.io import arff

INPUTS = {
    'GC': ('german.data',
           'https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data',
           'b21f3d81db8071257d5ff1deaeba1fd4303b62712e6fcc9715c7a86202cb5871'),
    'ACS': ('acs.zip',
            'https://www2.census.gov/programs-surveys/acs/data/pums/2018/1-Year/csv_pca.zip',
            '6194ade52892ddb0e41903f7d3b49399842f08eeebd42e6b19ee8e417affbf79'),
    'PD': ('pima.arff', 'https://api.openml.org/data/v1/download/37/diabetes.arff',
           '4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40'),
}
FEATURES = {
    'GC': ('checking', 'duration', 'credit_history', 'purpose', 'amount', 'savings',
           'employment_since', 'installment_rate', 'personal_status_and_sex', 'other_debtors',
           'residence_since', 'property', 'age', 'other_installment_plans', 'housing',
           'existing_credits', 'job', 'dependents', 'telephone', 'foreign_worker'),
    'ACS': tuple(ACSIncome.features),
    'PD': ('preg', 'plas', 'pres', 'skin', 'insu', 'mass', 'pedi', 'age'),
}
CATEGORICAL = {
    'GC': (0, 2, 3, 5, 6, 8, 9, 11, 13, 14, 16, 18, 19),
    'ACS': (1, 2, 3, 4, 5, 6, 8, 9),
    'PD': (),
}
MASTER = 'signed-reasons-audit/2026-12-07/v1'


def ids(*parts):
    return hashlib.sha256(json.dumps([MASTER, *parts], separators=(',', ':')).encode()).hexdigest()


def seed(*parts):
    return int(ids(*parts)[:8], 16)


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def fetch(inputs):
    inputs.mkdir(parents=True, exist_ok=True)
    for f, url, want in INPUTS.values():
        dest = inputs / f
        if not dest.exists():
            tmp = dest.with_suffix('.partial')
            request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (research reproduction)'} )
            with urllib.request.urlopen(request, timeout=120) as r, tmp.open('wb') as o:
                shutil.copyfileobj(r, o)
            if digest(tmp) != want:
                raise ValueError(f'Digest mismatch at download: {url}')
            tmp.replace(dest)
        if digest(dest) != want:
            raise ValueError(f'Digest mismatch: {dest}')


def load(dataset, inputs):
    f, _, want = INPUTS[dataset]
    path = inputs / f
    if digest(path) != want:
        raise ValueError(f'Digest mismatch: {path}')
    cols = list(FEATURES[dataset])
    if dataset == 'GC':
        data = pd.read_csv(path, sep=r'\s+', header=None, names=cols + ['class'])
        for j in CATEGORICAL[dataset]:
            data[cols[j]] = data[cols[j]].str.removeprefix('A').astype(int)
        if set(data['class']) != {1, 2}:
            raise ValueError('Unexpected German Credit classes')
        y = (data['class'] == 2).astype('int8')  # 1 = bad credit
        x = data[cols]
    elif dataset == 'PD':
        raw, _ = arff.loadarff(path)
        data = pd.DataFrame(raw)
        if set(data['class']) != {b'tested_positive', b'tested_negative'}:
            raise ValueError('Unexpected Pima classes')
        y = (data['class'] == b'tested_positive').astype('int8')
        x = data[cols]  # keep original OpenML numeric values, including zeros
    else:
        assert dataset == 'ACS'
        with zipfile.ZipFile(path) as z, z.open('psam_p06.csv') as f:
            usecols = cols + ['PINCP', 'PWGTP', 'SERIALNO', 'SPORDER']
            data = pd.read_csv(f, usecols=usecols, dtype={'SERIALNO': str})
        raw_rows = len(data)
        data = ACSIncome._preprocess(data)  # canonical adult_filter, before assignment
        x = data[cols].fillna(-1)  # folktables negative sentinel; categorical code -1 retained
        y = (data['PINCP'] > 50000).astype('int8')
        if data[['SERIALNO', 'SPORDER']].isna().any().any() or data.duplicated(['SERIALNO', 'SPORDER']).any():
            raise ValueError('ACS person/household keys must be present and person keys unique')
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError(f'Unexpected nonfinite predictor in {dataset}')
    rows = x.astype('float64').copy()
    rows['label'] = y
    if dataset == 'ACS':
        unique_group_ids = {g: ids(dataset, 'serial', g) for g in data['SERIALNO'].unique()}
        rows['group_id'] = data['SERIALNO'].map(unique_group_ids)
        rows['record_id'] = [ids(dataset, 'person', g, int(p)) for g, p in zip(rows.group_id, data.SPORDER)]
    else:
        rows['group_id'] = [ids(dataset, 'input', row.tolist()) for row in x.to_numpy(dtype=np.float64)]
        rows['record_id'] = [ids(dataset, 'source-row', int(i)) for i in data.index]
        raw_rows = len(data)
    return rows, raw_rows


def assign(rows, dataset):
    # Order-independent (cryptographic hash sort) group assignment, not stratified on y.
    groups = rows['group_id'].unique().tolist()
    groups.sort(key=lambda g: ids(dataset, 'split', g))
    n = len(groups)
    a, b = int(.7*n), int(.8*n)
    group_set = dict.fromkeys(groups[:a], 'train') | dict.fromkeys(groups[a:b], 'select') | dict.fromkeys(groups[b:], 'test')
    rows = rows.assign(role=rows.group_id.map(group_set))
    representatives = rows.assign(_order=[ids(dataset, 'representative', r) for r in rows.record_id])
    representatives = representatives.sort_values('_order').drop_duplicates('group_id')
    dev_order = sorted(groups[a:b], key=lambda g: ids(dataset, 'pilot-draw', g))
    pilot = set(dev_order[:12])
    probe = set(dev_order[:64])
    test = set(sorted(groups[b:], key=lambda g: ids(dataset, 'heldout-draw', g))[:400 if dataset == 'ACS' else n])
    splits = {
        'train': rows[rows.role == 'train'].sort_values('record_id'),
        'select': representatives[representatives.group_id.isin(pilot)].drop(columns='_order').sort_values('group_id'),
        'probe': representatives[representatives.group_id.isin(probe)].drop(columns='_order').sort_values('group_id'),
        'test': representatives[representatives.group_id.isin(test)].drop(columns='_order').sort_values('group_id'),
    }
    assert len(splits['select']) == 12 and len(splits['test']) == len(test)
    return rows, splits


def prepare(inputs, dest):
    dest.mkdir(parents=True, exist_ok=True)
    membership = []
    counts = {}
    for dataset, cols in FEATURES.items():
        rows, raw_count = load(dataset, inputs)
        rows, splits = assign(rows, dataset)
        permuted, replay_splits = assign(rows.sample(frac=1, random_state=1).drop(columns='role'), dataset)
        pd.testing.assert_series_equal(rows.set_index('record_id').role.sort_index(),
                                       permuted.set_index('record_id').role.sort_index())
        for role in splits:
            pd.testing.assert_frame_equal(splits[role].reset_index(drop=True), replay_splits[role].reset_index(drop=True))
            splits[role].to_parquet(dest / f'{dataset}_{role}.parquet', index=False)
        # Stable train-only uniform background sample. Stored order is part of the game.
        bg = splits['train'].assign(_order=[ids(dataset, 'background', r) for r in splits['train'].record_id])
        bg = bg.sort_values('_order').head(16).drop(columns=['_order', 'label'])
        bg.to_parquet(dest / f'{dataset}_background.parquet', index=False)
        membership.append(rows.assign(split=dataset, parent='', unit_id=rows.record_id)
                          [['split', 'parent', 'record_id', 'unit_id', 'group_id', 'role']])
        counts[dataset] = {'raw_rows': raw_count, 'features': list(cols), 'eligible_rows': len(rows),
                           'split_rows': rows.role.value_counts().to_dict(),
                           'split_groups': rows.groupby('role').group_id.nunique().to_dict(),
                           'selected_rows': {k: len(v) for k, v in splits.items()},
                           'background_rows': bg.record_id.tolist()}
        # Lock creation needs only IDs, not features, predictions or labels, from this output.
        splits['test'][['group_id','record_id']].to_csv(dest / f'{dataset}_test_keys.csv', index=False)
    pd.concat(membership).sort_values(['split','record_id']).to_csv(dest / 'membership.csv.gz', index=False,
                                                                  compression={'method':'gzip','mtime':0})
    (dest / 'counts.json').write_text(json.dumps(counts, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--out', type=Path)
    p.add_argument('--fetch', action='store_true')
    a = p.parse_args()
    if a.fetch:
        fetch(a.inputs)
    if a.out:
        prepare(a.inputs, a.out)
