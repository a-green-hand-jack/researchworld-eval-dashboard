"""Versioned public data and case-disjoint assignments; no test outcome scoring."""
import argparse
import hashlib
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from folktables import ACSIncome, adult_filter

FILES = {
    'german.data': ('https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data',
                    'b21f3d81db8071257d5ff1deaeba1fd4303b62712e6fcc9715c7a86202cb5871'),
    'csv_pca.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip',
                    'fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882'),
}
GERMAN = ('checking_status duration credit_history purpose credit_amount savings_status employment '
          'installment_commitment personal_status other_parties residence_since property_magnitude '
          'age other_payment_plans housing existing_credits job num_dependents own_telephone foreign_worker').split()
CATEGORICAL = {
    'german': [i for i in range(20) if i not in (1,4,7,10,12,15,17)],
    'acs': [i for i, f in enumerate(ACSIncome.features) if f not in ('AGEP', 'WKHP')],
}


def key(*parts):
    return int.from_bytes(hashlib.blake2b(json.dumps(parts, separators=(',',':')).encode(),
                                           digest_size=8, person=b'shap-study-v1').digest(), 'little')


def verify(path, digest):
    with path.open('rb') as f:
        actual = hashlib.file_digest(f, 'sha256').hexdigest()
    if actual != digest:
        raise ValueError(f'{path}: expected {digest}, got {actual}')


def fetch(path):
    path.mkdir(parents=True, exist_ok=True)
    for name,(url, digest) in FILES.items():
        dest = path / name
        if not dest.exists():
            tmp = dest.with_suffix('.download')
            urllib.request.urlretrieve(url, tmp)
            verify(tmp, digest)
            tmp.replace(dest)
        verify(dest, digest)


def german(path):
    data = pd.read_csv(path / 'german.data', sep=r'\s+', names=GERMAN+['label'])
    data.insert(0, 'id', np.arange(1, len(data)+1).astype(str))
    duplicates = data.duplicated(GERMAN, keep='first')
    clean = data.loc[~duplicates].copy().set_index('id', drop=False)
    # Outcome orientation: UCI 1=good, 2=bad; positive modeled class is bad credit.
    clean['y'] = (clean['label'] == 2).astype(int)
    ids = sorted(clean.index, key=lambda i: (key('german-partition', i), i))
    if len(ids) < 1000:
        # Preserve disjoint no-quota assignment after exact-covariate deduplication.
        fit_end, cal_end = int(.60*len(ids)), int(.75*len(ids))
    else:
        fit_end, cal_end = 600, 750
    return clean, GERMAN, {'fit': ids[:fit_end], 'cal': ids[fit_end:cal_end], 'test': ids[cal_end:]}, {
        'source_rows':len(data), 'dropped_duplicate_covariates':int(duplicates.sum())}


def acs(path):
    feats = ACSIncome.features
    with zipfile.ZipFile(path / 'csv_pca.zip') as z:
        file_fields = ['RELSHIPP' if f=='RELP' else f for f in feats]
        data = pd.read_csv(z.open('psam_p06.csv'), usecols=file_fields+['SERIALNO','SPORDER','PINCP','PWGTP'],
                           dtype={'SERIALNO': str}, low_memory=False).rename(columns={'RELSHIPP':'RELP'})
    eligible = adult_filter(data)
    # RELSHIPP replaces the old RELP relationship field; 37/38 are group quarters (2024 PUMS dictionary).
    house = eligible.loc[~eligible['RELP'].isin([37,38])].copy()
    house['id'] = house['SERIALNO'] + ':' + house['SPORDER'].astype(str)
    house.set_index('id', drop=False, inplace=True, verify_integrity=True)
    house['y'] = (house['PINCP'] > 50000).astype(int)  # official folktables ACSIncome target, unadjusted PINCP
    if house[feats].isna().any().any():
        # folktables ACSIncome uses -1 postprocessing. Field transforms are frozen on the fit partition.
        house.loc[:, feats] = house[feats].fillna(-1)
    groups = house['SERIALNO'].unique()
    ids = sorted(groups, key=lambda i: (key('acs-household', i), i))
    # Preserve the original test and base-calibration slots; reserve extra focal calibration
    # households before fit regardless of whether all will later be used.
    cal_groups, test_groups = ids[:250]+ids[890:1280], ids[250:890]
    pool = house[house['SERIALNO'].isin(ids[:1280])]
    by_house = {h: list(frame.index) for h, frame in pool.groupby('SERIALNO')}
    def members(gs):
        return [min(by_house[h], key=lambda i: (key('acs-member', i), i)) for h in gs]
    fit = list(house.index[~house['SERIALNO'].isin(ids[:1280])])
    return house, feats, {'fit': fit, 'cal': members(cal_groups), 'test': members(test_groups)}, {
        'source_rows': len(data), 'stock_eligible': len(eligible), 'eligible_housing_unit_people': len(house),
        'eligible_households': len(ids), 'reserved_cal_households': len(cal_groups),
        'reserved_test_households': len(test_groups), 'complete_case_query_fields_after_fill':True}


def prepare(path, out):
    out.mkdir(parents=True,exist_ok=True)
    for label, loader in [('german',german), ('acs',acs)]:
        data, fields, partition, info = loader(path)
        fit = partition['fit']
        # Fit uses all eligible people outside reserve households; pilot uses only fit records.
        bg = sorted(fit, key=lambda i: (key(label,'background',i),i))[:32]
        bg_set = set(bg)
        pilot_pool = [i for i in fit if i not in bg_set]
        if label == 'acs':
            pool = data.loc[pilot_pool, ['SERIALNO']].copy()
            pool['sort'] = [key(label,'pilot-member',i) for i in pool.index]
            pilot_pool = list(pool.sort_values('sort').drop_duplicates('SERIALNO').index)
        pilot = sorted(pilot_pool, key=lambda i:(key(label,'pilot',i),i))[:32]
        test_scale = sorted(partition['test'], key=lambda i:(key(label,'test-scale',i),i))[:128]
        test_timing = sorted(partition['test'], key=lambda i:(key(label,'test-timing',i),i))[:64]
        assert len(set(fit)&set(partition['test']))==0 and len(set(fit)&set(partition['cal']))==0
        frame = data[['id','y']+fields].copy()
        if label == 'acs':
            frame['household'] = data['SERIALNO']
        frame.reset_index(drop=True).to_parquet(out/f'{label}_data.parquet',index=False)
        assignment = pd.DataFrame([(i,p) for p, ids in partition.items() for i in ids], columns=['id','split'])
        assignment['base_calibration'] = assignment['id'].isin(partition['cal'][:250])
        assignment['background'] = assignment['id'].isin(bg)
        assignment['pilot'] = assignment['id'].isin(pilot)
        assignment['test_scale'] = assignment['id'].isin(test_scale)
        assignment['test_timing'] = assignment['id'].isin(test_timing)
        assignment.to_parquet(out/f'{label}_assignments.parquet',index=False)
        info.update({'fields':fields, 'categorical_field_indices':CATEGORICAL[label],
                     'counts':{p:len(i) for p,i in partition.items()}, 'background_ids_in_order':bg,
                     'pilot_ids_in_order':pilot, 'scale_test_ids_in_order':test_scale, 'timing_test_ids_in_order':test_timing})
        (out/f'{label}_data_manifest.json').write_text(json.dumps(info,indent=2)+'\n')
        print(label,info['counts'],flush=True)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--raw',type=Path,default=Path('raw'))
    cli.add_argument('--out',type=Path,default=Path('work'))
    cli.add_argument('--fetch',action='store_true')
    args=cli.parse_args()
    if args.fetch: fetch(args.raw)
    for name,(_,digest) in FILES.items(): verify(args.raw/name,digest)
    prepare(args.raw,args.out)


if __name__=='__main__': main()
