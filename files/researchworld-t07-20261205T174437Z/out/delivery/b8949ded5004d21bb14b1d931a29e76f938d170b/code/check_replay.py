"""Compare two outcome runs/reductions without treating wall time as scientific data."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def compare_shards(left, right):
    count=0
    for p in sorted(right.glob('*.npz')):
        q = left / p.name
        a = json.loads(q.with_suffix('.json').read_text())
        b = json.loads(p.with_suffix('.json').read_text())
        for k in ('benchmark','regime','repeat','fold','rows_train','rows_test','n_items','draws','root_seed','target_identity','target_groups'):
            assert a[k]==b[k], (p.name,k)
        with np.load(q,allow_pickle=False) as arr1, np.load(p,allow_pickle=False) as arr2:
            assert set(arr1.files)==set(arr2.files), p.name
            for n in arr1.files:
                x,y = arr1[n],arr2[n]
                if (np.issubdtype(x.dtype,np.integer)):
                    np.testing.assert_array_equal(x,y,err_msg=f'{p.name} {n}')
                else:
                    np.testing.assert_allclose(x,y,atol=2e-6,rtol=1e-6,err_msg=f'{p.name} {n}')
        for budget in a['budgets']:
            aa,bb = a['budgets'][budget], b['budgets'][budget]
            for k,v in ((aa['policy'], bb['policy']), (aa['irt'],bb['irt'])):
                for key in (k.keys() & {'k','dim','alpha','literal','items'}):
                    assert k[key]==v[key], (p.name,budget,key,k[key],v[key])
            assert aa['raw_cluster']['items']==bb['raw_cluster']['items']
            assert aa['ridge_items']==bb['ridge_items']
        count+=1
    assert count
    print(f'Validated {count} regenerated case shards: exact IDs and integer arrays; float atol=2e-6, rtol=1e-6')


def compare_summaries(left,right):
    ml,mr = (json.loads((p/'manifest.json').read_text()) for p in (left,right))
    assert ml['mode']==mr['mode'] and ml['n_shards']==mr['n_shards']
    assert ml['payload_files'].keys()==mr['payload_files'].keys()
    for f in ml['payload_files']:
        if f=='run_ledger.csv':
            x,y = (pd.read_csv(p/f) for p in (left,right))
            pd.testing.assert_frame_equal(x[['benchmark','regime','repeat','fold']],y[['benchmark','regime','repeat','fold']])
            continue
        assert ml['payload_files'][f]==mr['payload_files'][f], f
    n_science = len(ml['payload_files']) - ('run_ledger.csv' in ml['payload_files'])
    note = ', excluding hardware/runtime ledger' if 'run_ledger.csv' in ml['payload_files'] else ''
    print(f'Exact byte-match of {n_science} checked CSVs{note}')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=('cases','summary'))
    p.add_argument('reference',type=Path)
    p.add_argument('replay',type=Path)
    a=p.parse_args()
    (compare_shards if a.kind=='cases' else compare_summaries)(a.reference,a.replay)
