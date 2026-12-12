"""Compare regenerated results without conflating wall time and scientific outputs."""
from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from .extract import read
from .fetch import sha256


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('frozen',type=Path)
    p.add_argument('reproduced',type=Path)
    a=p.parse_args()
    both=('curves.json','thresholds.json','contrasts.json','mse_decomposition.json','stress_interactions.json',
          'fit_diagnostics.json','exploratory_frontier.json',
          'row_losses.parquet','paired_family_losses.parquet','stress_family_losses.parquet',
          'task_summary.parquet','sparse_count_endpoint.csv')
    for name in both:
        x,y=a.frozen/name,a.reproduced/name
        if sha256(x)==sha256(y):
            print(name, 'byte-identical')
        elif name.endswith('.parquet'):
            pd.testing.assert_frame_equal(pd.read_parquet(x),pd.read_parquet(y),rtol=1e-9,atol=1e-12)
            print(name, 'matches numerical tolerance and keys')
        elif name.endswith('.csv'):
            pd.testing.assert_frame_equal(pd.read_csv(x),pd.read_csv(y),check_exact=True)
            print(name, 'matches counts and keys')
        else:
            def compare(p,q, key=''):
                if isinstance(p,dict) and isinstance(q,dict) and set(p)==set(q):
                    for k in p: compare(p[k],q[k],key+'/'+k)
                elif isinstance(p,list) and isinstance(q,list) and len(p)==len(q):
                    for i, (v,w) in enumerate(zip(p,q)): compare(v,w,key+'/'+str(i))
                elif isinstance(p,float) and isinstance(q,float):
                    if not np.isclose(p,q,rtol=1e-9,atol=1e-12):
                        raise ValueError((key,p,q))
                elif type(p) is not type(q) or p!=q:
                    raise ValueError((key,p,q))
            compare(read(x),read(y))
            print(name,'matches keys, verdicts and numerical tolerance')
    x,y=map(lambda r:read(r/'panels.json'),(a.frozen,a.reproduced))
    if len(x)!=len(y):
        raise ValueError('panel count changed')
    for p,q in zip(x,y):
        for k in ('suite','fold','regime','selection_region','train_ref','panels','joint_with_ref','joint_with_aopt','portfolio_size'):
            if p[k]!=q[k]:
                raise ValueError(f'{k} differing in fold {p["fold"]}/{p["regime"]}')
    print('panels.json: identical membership, reference identities and portfolio sizes (timing fields excluded)')


if __name__=='__main__':
    main()
