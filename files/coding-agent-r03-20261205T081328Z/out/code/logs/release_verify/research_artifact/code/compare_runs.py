#!/usr/bin/env python3
"""Compare completed run trees, excluding clocks and RSS from equality targets."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main(ref, new):
    baseline, candidate = [json.loads((p / 'COMPLETE.json').read_text()) for p in (ref,new)]
    for key in ('pilot','seed','rows'):
        assert baseline[key] == candidate[key], key
    assert not candidate['pilot']
    for file in ('summary/means.csv','summary/contrasts.csv'):
        pd.testing.assert_frame_equal(pd.read_csv(ref / file),pd.read_csv(new / file),
                                      rtol=1e-10,atol=1e-10,check_exact=False)
        print('Matched',file)
    assert json.loads((ref / 'folds.json').read_text()) == json.loads((new / 'folds.json').read_text())
    paths = [json.loads((p / 'plans.json').read_text()) for p in (ref,new)]
    assert len(paths[0]) == len(paths[1])
    for q,r in zip(*paths):
        qgap, rgap = q.pop('greedy_gap',[]), r.pop('greedy_gap',[])
        assert q==r
        assert len(qgap)==len(rgap)
        for a,b in zip(qgap,rgap):
            x,y = a.pop('relative'),b.pop('relative')
            assert a==b
            if x is None:
                assert y is None
            else:
                np.testing.assert_allclose(x,y,atol=1e-10,rtol=1e-10)
    print('Matched all folds and panel paths')
    if (ref / 'cases.parquet').exists():
        pd.testing.assert_frame_equal(pd.read_parquet(ref / 'cases.parquet'),pd.read_parquet(new / 'cases.parquet'),
                                      atol=1e-10,rtol=1e-10,check_exact=False)
        print('Matched case-level predictions reduced to losses and supports')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path)
    p.add_argument('regenerated',type=Path)
    a = p.parse_args()
    main(a.reference,a.regenerated)
