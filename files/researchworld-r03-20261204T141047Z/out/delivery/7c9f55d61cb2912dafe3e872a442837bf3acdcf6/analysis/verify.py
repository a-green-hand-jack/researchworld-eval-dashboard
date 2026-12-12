"""Compare a fresh reproduction with the released result tables (ignore runtime telemetry)."""
import argparse
import json
from pathlib import Path

import pandas as pd


def compare(reference,reproduced):
    n=0
    for path in sorted(reference.glob('*.csv')):
        other=reproduced/path.name
        r=pd.read_csv(path,keep_default_na=True)
        b=pd.read_csv(other,keep_default_na=True)
        if path.name in ('family_losses.csv','family_contrasts.csv'):
            # The OLL family tables are intentionally not redistributed.
            b=b[b.dataset.isin(r.dataset.unique())]
        r=r.drop(columns=['fit_tune_seconds','prewrite_seconds'],errors='ignore')
        b=b.drop(columns=['fit_tune_seconds','prewrite_seconds'],errors='ignore')
        pd.testing.assert_frame_equal(r.reset_index(drop=True),b.reset_index(drop=True),
                                      check_dtype=False,check_exact=False,atol=1e-7,rtol=1e-8)
        print(f'{path.name}: {len(r)} rows match')
        n+=1
    for name in ('cohort.json','synthetic.json','availability_checks.json'):
        if name=='availability_checks.json' and not (reference/name).exists():
            continue
        r=json.loads((reference/name).read_text())
        b=json.loads((reproduced/name).read_text())
        if name=='cohort.json':
            for cohort in r+b:
                cohort.pop('runtime')
        assert r==b,name
        print(f'{name}: matches (excluding runtime)')
        n+=1
    assert n>=10,'expected released result tables, not an empty LFS/sparse checkout'
    print(f'{n} outputs verified')


if __name__=='__main__':
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('reference',type=Path)
    ap.add_argument('reproduced',type=Path)
    args=ap.parse_args()
    compare(args.reference,args.reproduced)
